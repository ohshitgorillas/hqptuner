"""The settle loop every write lane rides after a restart or an engine reload.

A restore restarts the daemon; a matrix/speakers form POST reloads the
engine. Either way the lane that wrote has to wait for the daemon to
serve again and then confirm what actually landed — HQPTuner never reports a
success it did not read back.

Every write lane rides this one loop: take a deadline off the manager's clock,
try a flaky probe, treat ``httpx.HTTPError`` as the expected post-restart
transient rather than a failure, sleep, and give up honestly at the deadline.
One implementation means the retry semantics cannot drift apart between lanes,
which is exactly the class of bug a readback-verify path must not have.

Pacing goes through the manager's clock, ``mgr.clock``, which the suite hands
in advancing (docs/testing.md §7). A lane that reaches for
``asyncio.sleep`` or ``time.monotonic`` instead is a review flag.
"""

from __future__ import annotations

import contextlib
import logging
from dataclasses import dataclass
from typing import TYPE_CHECKING

import httpx

from hqptuner.conf import httpauth
from hqptuner.engine.controlerrors import ControlError
from hqptuner.lanes import archivesource

if TYPE_CHECKING:  # avoid a circular import at runtime
    from collections.abc import Awaitable, Callable, Sequence

    from hqptuner.conf.mac.matrixform import FilePart
    from hqptuner.core.manager import ConnectionManager

log = logging.getLogger(__name__)

ZIP_MAGIC = b"PK\x03\x04"
#: How often the 8088 readiness probe re-asks inside the restart window.
HTTP_READY_INTERVAL = 1.0


@dataclass(frozen=True)
class Mark:
    """Where the manager's connection history stood when a write began."""

    connects: int
    drops: int


async def restore(mgr: ConnectionManager, cfgfile: bytes, *, mark: Mark | None, scope: str = "system") -> None:
    """POST a settings archive to ``/restore``, then start reconnecting the control lane it killed.

    Every restore the app submits goes through here, so every one of them reports
    its restart at once (``ConnectionManager.restarting``) instead of at the next
    poll. ``mark`` is the caller's ``mark_connect``, taken before the restore and
    handed to ``await_ready`` after: the drop follows the mark, not a fresh read
    of ``ready``, so a connect body that finishes during the POST is neither
    dropped from under the caller nor waited for by it. Those two decisions are
    one decision, made once.
    """
    await mgr.require_http().restore(cfgfile, scope=scope)
    if mark is not None:
        await mgr.restarting()


async def submit_config(mgr: ConnectionManager, fields: dict[str, str], *, mark: Mark | None) -> None:
    """POST a whole ``/config`` form, then start reconnecting the control lane the restart it causes killed.

    ``mark`` is the caller's ``mark_connect``, exactly as ``restore`` takes it.
    """
    await mgr.require_http().post_config(fields)
    if mark is not None:
        await mgr.restarting()


async def submit_matrix(
    mgr: ConnectionManager, fields: dict[str, str], parts: Sequence[FilePart], *, mark: Mark | None, action: str = ""
) -> None:
    """POST a whole ``/matrix`` form, then start reconnecting the control lane the engine reload it causes killed.

    ``action`` is the profile verb it goes to, ``save`` or ``delete``, empty for the matrix itself. ``mark`` is the
    caller's ``mark_connect``, exactly as ``restore`` takes it.
    """
    await mgr.require_http().post_matrix(fields, parts, action)
    if mark is not None:
        await mgr.restarting()


def mark_connect(mgr: ConnectionManager) -> Mark | None:
    """Return the manager's connect and drop counts while it holds a whole control connection, else None.

    None says there is no whole control connection for the restart to kill, so
    ``await_ready`` has nothing to wait for and returns at once. It reads
    ``connected`` rather than ``ready``: an install whose configuration lane is
    down still has a control connection the restart will take, and a caller that
    marked None there would return without waiting for the restart at all.
    """
    return Mark(mgr.connects, mgr.drops) if mgr.connected.is_set() else None


async def await_ready(mgr: ConnectionManager, mark: Mark | None) -> bool:
    """Wait until BOTH lanes are up on a control connection made after ``mark``, or the alarm window passes.

    Three things have to be true together, and each clause is one of them.

    ``mgr.connects > mark.connects`` is a control connection established after the
    write. ``mgr.drops_at_connect > mark.drops`` is that connection having been made
    after the manager had already seen the daemon go away: ``restarting`` drops the
    control lane the instant the POST returns, but hqplayerd goes on answering on 4321
    for a moment yet (docs/protocol.md:88), so a reconnect can land on the
    instance that has not restarted, and returning on it is the Unreachable a user sees
    after a Connected they should never have been shown. ``mgr.ready`` is both lanes
    standing now — the control connection whole and the 8088 configuration lane having
    answered. The control port and the web server do not come back together, and a
    connect completing while the web server is still starting would otherwise release
    this wait with the configuration lane down.

    ``http_ok`` is stamped only by the connect body and the poll (``core.loader``), and
    the connect body stamps it immediately before advancing ``connects`` — so once the
    first clause holds, any ``http_ok`` read here was stamped at or after that
    qualifying connect. A value carried over from before the write cannot satisfy it.

    The deadline runs on the manager's clock, like every other lane wait. The wake is
    every edge either lane reports (``mgr.changed``), so the wait returns on the edge
    that satisfies it.

    Only a caller whose write restarts the daemon belongs here. A reload that leaves the
    control connection standing never produces a qualifying connect, so this would spend
    the whole window and then report failure on a write that worked.

    Best-effort: False means the deadline passed or there was nothing to wait
    for, which the caller reports rather than papers over.
    """
    if mark is None:
        return False
    end = mgr.clock.monotonic() + mgr.alarm_threshold
    while not (mgr.connects > mark.connects and mgr.drops_at_connect > mark.drops and mgr.ready):
        remaining = end - mgr.clock.monotonic()
        if remaining <= 0:
            return False
        await mgr.clock.wait(mgr.changed, remaining)
        mgr.changed.clear()
    return True


async def resync_engine_state(mgr: ConnectionManager) -> None:
    """Re-read the engine after something restarted it, so nothing reads the old engine's answers.

    ``state``, ``enums`` and ``live`` all describe a daemon process that is gone the moment a
    restore restarts it, and only the poll loop refreshes them — a second later. Anything reading
    in between (``overrides.live_overrides``, and so every save and auto-save) reports the settings
    of the engine that was running BEFORE the restart and writes them into the preset that just
    replaced it.

    Invalidated first and refilled second on purpose: the fetch can fail, and a reader that lands
    on ``state = None`` overlays nothing, which stores the config as loaded. Stale answers are the
    one outcome this must never leave behind.
    """
    mgr.readings.live.forget()
    mgr.readings.state = None
    client = mgr.control
    if client is None:
        return
    try:
        state = await client.get_state()
        enums = await client.get_all_enumerations()
    except ControlError as exc:
        # the poll loop's own reconnect refills both; until then None is the honest answer
        log.warning("engine resync after restart failed: %s", exc)
        return
    mgr.readings.state, mgr.readings.enums = state, enums


async def await_http_ready(mgr: ConnectionManager) -> bool:
    """Wait until the HTTP config lane serves again.

    The daemon restarts on a preset load and on every restore, and its active
    label flips before the restart completes, so a caller must not read 'label
    switched' as 'ready to write'.
    """

    async def probe() -> bool:
        await mgr.require_http().get_config()
        return True

    return bool(await poll_until(mgr, probe, interval=HTTP_READY_INTERVAL))


async def poll_until[T](
    mgr: ConnectionManager,
    probe: Callable[[], Awaitable[T | None]],
    *,
    interval: float,
    deadline: float | None = None,
) -> T | None:
    """Call ``probe`` until it answers truthily, then return that answer.

    ``httpx.HTTPError`` from the probe is the post-restart transient (connection
    refused, 502 out of the reload window), not a verdict — keep polling. A
    falsy answer means "not there yet", same treatment. Returns ``None`` when the
    deadline passes first, which every caller reports as an unconfirmed apply
    rather than papering over.

    ``deadline`` defaults to the alarm threshold: the window past which the
    manager already calls the daemon unreachable, so waiting longer here would
    only duplicate that alarm.
    """
    end = mgr.clock.monotonic() + (mgr.alarm_threshold if deadline is None else deadline)
    while mgr.clock.monotonic() < end:
        with contextlib.suppress(httpx.HTTPError):
            result = await probe()
            if result:
                return result
        await mgr.clock.sleep(interval)
    return None


async def reread[T](mgr: ConnectionManager, page: Awaitable[T]) -> T | None:
    """Read a ``page`` the daemon served before a post, or None while it is mid-restart.

    It answered this apply before the post, so a refusal here is the restart and no verdict on the password.
    """
    http = mgr.require_http()
    try:
        return await page
    except httpauth.AuthRefused:
        http.retract_refusal()
    except httpx.HTTPError as exc:
        log.debug("the page did not answer after the post: %s", exc)
    return None


async def fresh_backup(mgr: ConnectionManager) -> bytes | None:
    """Return the settings archive (``lanes/archivesource``), or ``None`` while the daemon is mid-restart.

    A restarting daemon answers /backup with something that is not a zip yet —
    reading a config out of it would report garbage as realized state, so the
    zip magic is checked before anything parses the bytes.
    """
    data = await archivesource.settings_archive(mgr)
    return data if data[:4] == ZIP_MAGIC else None
