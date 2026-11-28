"""The rescan bracket a Station builder check runs inside: a device rescan, an observation, the live settings put back.

A check that only rescans (Refresh devices, the USB listings) needs no other config on the daemon, but the rescan
itself costs: it stops the engine, and the engine comes back on the config file, which never learned a live-routed
setting. The bracket captures the live settings the engine runs (``live_snapshot``) before the rescan, runs
``engineread.refresh_devices``, runs the observation on the refreshed forms, then puts the captured settings back
through ``lane.apply_preset``, which reads each back. The Output drawer's own rescan is not changed.

An engine whose chain is unknown has nothing to capture: the rescan still runs and the result says nothing was put back.
The settings go back when the observation raised too, and its error propagates after them.

It runs under the lock every check shares (``checkbracket.serialized``), so a rescan never runs inside another check's
bracket. None is refused and none waits for idle: interrupting playback is the user's call to spend.
"""

from __future__ import annotations

import contextlib
from dataclasses import dataclass
from typing import TYPE_CHECKING

from hqptuner.core import engineread
from hqptuner.core.checks import checkbracket
from hqptuner.engine.view import EngineView
from hqptuner.lanes import matrixlane
from hqptuner.lanes.live import lane
from hqptuner.lanes.live.lane import LiveApplyReport
from hqptuner.lanes.live.snapshot import MATRIX_PROFILE, ChainUnknownError, live_snapshot

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable

    from hqptuner.core.manager import ConnectionManager


@dataclass(frozen=True)
class Rescanned[T]:
    """A check's observation, beside the readback report of the live settings put back; ``None`` when none were."""

    answer: T
    restored: LiveApplyReport | None


def _captured(mgr: ConnectionManager) -> dict[str, str]:
    """Return the live settings in ``lane.apply_preset`` terms; ``ChainUnknownError`` when the chain is unknown."""
    return {field: shown["value"] for field, shown in live_snapshot(mgr).fields.items()}


async def _put_back(mgr: ConnectionManager, captured: dict[str, str] | None) -> LiveApplyReport | None:
    """Apply ``captured`` to the engine, readback-verified; the matrix profile goes last, as a snapshot's does."""
    if captured is None:
        return None
    fields = dict(captured)
    profile = fields.pop(MATRIX_PROFILE, None)
    report = await lane.apply_preset(mgr, fields) if fields else LiveApplyReport()
    current = EngineView.of(mgr.readings).read(MATRIX_PROFILE)
    if profile is not None and ("" if current is None else current.value) != profile:
        await matrixlane.switch_profile(mgr, profile)
    return report


async def run[T](mgr: ConnectionManager, observe: Callable[[], Awaitable[T]]) -> Rescanned[T]:
    """Rescan the daemon's devices, run ``observe`` on the refreshed forms and put the live settings back.

    The settings are back, and read back, before this answers or raises.
    """
    async with checkbracket.serialized(mgr):
        captured: dict[str, str] | None = None
        with contextlib.suppress(ChainUnknownError):  # nothing to capture: the rescan runs and nothing goes back
            captured = _captured(mgr)
        await engineread.refresh_devices(mgr)
        try:
            answer = await observe()
        except BaseException:
            await _put_back(mgr, captured)
            raise
        return Rescanned(answer, await _put_back(mgr, captured))
