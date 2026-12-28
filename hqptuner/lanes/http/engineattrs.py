"""Write orchestration for the config-file-only engine attributes.

``engineconf`` holds the pure XML/zip editing; this module is the IO around it —
fetch the settings archive, edit the ``<engine>`` tag of the right members, push
it through ``POST /restore``, and confirm by reading the attributes back after
the daemon's self-restart. The connection manager owns reachability and
polling, not this lane's retry loop.

The hardware-acceleration attributes (``cuda``, ``multicore``, ``ecores``,
``lpcores``, ``nblocks``, ``cuda_dev``, ``cuda_cdev``) have no Control API setter,
so this is their only write path (manual §1.2). A Mac daemon serves no
``/restore``, and its ``/config`` form has a field for each but the three
``cuda`` ones, so there the whole form is posted instead (``macconfig``). Either
write restarts the daemon and interrupts playback; nothing here or above refuses
it for that reason — the user decides when.
"""

from __future__ import annotations

import contextlib
from dataclasses import dataclass
from functools import partial
from typing import TYPE_CHECKING

from hqptuner.conf import engineconf, presetconf
from hqptuner.lanes import archivesource, presetfields, settle
from hqptuner.lanes.http import macconfig

if TYPE_CHECKING:  # avoid a circular import at runtime
    from collections.abc import Awaitable, Callable

    from hqptuner.core.manager import ConnectionManager
    from hqptuner.lanes.http.readback import ReplacedDevice

# readback window after the restore, before reporting the apply unconfirmed —
# the restore restarts the daemon, so the window has to outlast that restart.
# Deliberately its own deadline rather than the alarm threshold or the shared
# settle helper: this lane's restart cost is known.
_VERIFY_WINDOW = 10.0
_VERIFY_INTERVAL = 0.5


@dataclass(frozen=True)
class EngineVerification:
    """An engine-attribute readback: whether every override landed, and the ``<engine>`` attributes last read."""

    applied: bool
    engine: dict[str, str]


@dataclass(frozen=True)
class EngineAttrsResult:
    """An engine-attribute write: its readback, the config members edited, and the size of the backup it began from.

    ``replaced`` are the output devices a Mac daemon put another in place of, because its page does not list them.
    """

    verified: EngineVerification
    members: list[str]
    backup_bytes: int
    replaced: list[ReplacedDevice]


async def verify(
    mgr: ConnectionManager, landed: Callable[[bytes], bool], settled: Callable[[bytes], Awaitable[bool]] | None = None
) -> bytes:
    """Poll a fresh backup until ``landed`` says its base config holds what was written, or the window ends.

    ``settled`` is a Mac form's own answer for the rest of what it posted, asked once ``landed`` says yes.
    Returns the last-read base config either way, so a caller can report what actually landed; empty when none was read.
    """
    last = b""

    async def probe() -> bool:
        nonlocal last
        fresh = await settle.fresh_backup(mgr)
        xml = b""
        if fresh is not None:
            with contextlib.suppress(engineconf.UnreadableArchiveError):
                xml = engineconf.base_config_xml(fresh, mgr.readings.active_config)
        if not xml:
            return False
        last = xml
        return landed(xml) and (settled is None or await settled(xml))

    # the write just restarted the daemon — spend the first interval waiting
    await mgr.clock.sleep(_VERIFY_INTERVAL)
    await settle.poll_until(mgr, probe, interval=_VERIFY_INTERVAL, deadline=_VERIFY_WINDOW)
    return last


def _with_carried_live_fields(mgr: ConnectionManager, backup: bytes, active: str | None) -> bytes:
    """``backup`` with the running live-domain settings (store as fallback) written into its working config member.

    This restore restarts the daemon onto that member, and a live edit never wrote
    those settings to any file — so without this the engine-attribute apply costs
    the user the mode, filters and shapers they saved (``presetfields``).
    """
    stored = presetfields.carried_live_fields(mgr)
    working = engineconf.base_config_xml(backup, active or None)
    member = engineconf.working_member_name(backup, active or None)
    if not stored or not working or member is None:
        return backup
    return engineconf.rewrite_zip(backup, {member: presetconf.apply_edits(working, stored)})


def _engine_of(xml: bytes) -> dict[str, str]:
    """Return the ``<engine>`` attributes of a config read back; none when nothing was read."""
    return engineconf.read_engine_attrs(xml) if xml else {}


def _holds(attrs: dict[str, str], overrides: dict[str, str]) -> bool:
    return all(attrs.get(key) == want for key, want in overrides.items())


async def _apply_form(mgr: ConnectionManager, backup: bytes, overrides: dict[str, str]) -> EngineAttrsResult:
    """Post ``overrides`` on a Mac daemon's whole ``/config`` form, which reaches the running config and no preset.

    The form has no field for the ``cuda`` attributes, yet the hardware card sends them on every apply: one holds when
    the file already says it, or leaves the attribute out and the override is what the daemon then runs on.
    """
    cuda = {key: value for key, value in overrides.items() if key in engineconf.CUDA_DEFAULTS}
    on_form = {key: value for key, value in overrides.items() if key not in cuda}
    form = macconfig.MacForm(on_form, {**presetfields.carried_live_fields(mgr), **on_form})
    mark = settle.mark_connect(mgr)
    sent = await form.submit(mgr, backup, mark=mark)

    def cuda_holds(xml: bytes) -> bool:
        return _holds({**engineconf.CUDA_DEFAULTS, **_engine_of(xml)}, cuda)

    xml = await verify(mgr, cuda_holds, partial(form.settled, mgr, sent))
    verdict = await form.judge(mgr, sent, xml)
    if sent.posted:
        await settle.await_ready(mgr, mark)
    return EngineAttrsResult(
        verified=EngineVerification(applied=not verdict.diff and cuda_holds(xml), engine=_engine_of(xml)),
        members=[archivesource.WORKING_CONFIG],
        backup_bytes=len(backup),
        replaced=verdict.replaced,
    )


async def apply(
    mgr: ConnectionManager,
    backup: bytes,
    overrides: dict[str, str],
    active: str | None,
    *,
    all_presets: bool,
) -> EngineAttrsResult:
    """Edit ``overrides`` into ``backup``'s ``<engine>`` tags and restore it, or post them on a Mac daemon's form.

    ``all_presets`` edits every snapshot in the archive; otherwise just the base
    config plus the active preset's snapshot. Raises ``httpx.HTTPError`` if the
    write itself fails; the caller decides how to report that.
    """
    if archivesource.is_mac(mgr.readings.info):
        return await _apply_form(mgr, backup, overrides)
    # under auto-save the active preset's data/cfgs mirror catches up on any
    # restore that happens anyway — swap in the store's copy before editing, so
    # the overrides land on the auto-saved state rather than a stale mirror
    mirror = presetfields.autosave_mirror(mgr)
    if mirror:
        backup = engineconf.rewrite_zip(backup, mirror)
    backup = _with_carried_live_fields(mgr, engineconf.with_boot_member(backup, active or None), active)
    members = engineconf.config_members(backup, active or None, all_presets=all_presets)
    modified = engineconf.edit_config_zip(backup, members, overrides)
    mark = settle.mark_connect(mgr)
    await settle.restore(mgr, modified, mark=mark, scope="system")

    def landed(xml: bytes) -> bool:
        return _holds(_engine_of(xml), overrides)

    xml = await verify(mgr, landed)
    # `verify` reads the 8088 lane back and cannot speak for the 4321 control connection,
    # which is still the dead one the restart left behind. After it rather than before,
    # so verify's own window is unchanged and this only adds the lane it cannot see.
    await settle.await_ready(mgr, mark)
    verified = EngineVerification(applied=landed(xml), engine=_engine_of(xml))
    return EngineAttrsResult(verified=verified, members=members, backup_bytes=len(backup), replaced=[])
