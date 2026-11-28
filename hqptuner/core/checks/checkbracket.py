"""The restore bracket a Station builder check runs inside, and the one lock every check shares.

A check that needs the daemon on another config than the one it runs (IPv6 here) takes it for as long as its
observation lasts. The bracket captures the realized running config as ``presetlane.save`` builds it, restores that
config with the check's fields written over it, awaits ready, runs the observation, then restores the captured config,
awaits ready and reads the config file back. A safety backup of what it found goes to disk before the first restore.

The restore back runs when the observation raised, and the observation's error propagates after it. The readback
names, field by field, any field the check changed that does not read its before-value again.

Checks run one at a time per manager (``serialized``): a check started while another runs waits until the first has
restored and read back, so it can never capture the first one's probe config as its "before". None is refused and none
waits for idle: interrupting playback is the user's call to spend.
"""

from __future__ import annotations

import asyncio
import logging
import weakref
from dataclasses import dataclass
from typing import TYPE_CHECKING

from hqptuner.conf import engineconf, presetconf, presetzip, xmledit
from hqptuner.conf.presetconf import UnknownFieldError
from hqptuner.fields import query
from hqptuner.fields.model import Attr, Codec
from hqptuner.lanes import settle
from hqptuner.presets.presetlane import NoRunningConfigToSaveError
from hqptuner.presets.realized import realized_config

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable

    from hqptuner.core.manager import ConnectionManager

log = logging.getLogger(__name__)

_LOCKS: weakref.WeakKeyDictionary[ConnectionManager, asyncio.Lock] = weakref.WeakKeyDictionary()


@dataclass(frozen=True)
class Readback:
    """Whether every field a check changed reads its before-value again, and the fields that do not."""

    restored: bool
    unrestored: list[str]


@dataclass(frozen=True)
class Checked[T]:
    """A check's observation, beside the readback that says the daemon is back on the config it had."""

    answer: T
    readback: Readback


def serialized(mgr: ConnectionManager) -> asyncio.Lock:
    """Return the lock every check of ``mgr`` runs under, one check at a time."""
    lock = _LOCKS.get(mgr)
    if lock is None:
        lock = _LOCKS[mgr] = asyncio.Lock()
    return lock


async def _running(mgr: ConnectionManager) -> tuple[bytes, bytes]:
    """Return a settings archive taken now and the realized running config in it, as ``presetlane.save`` stores it."""
    await settle.await_serving(mgr)  # the daemon restarts on every restore; backup() needs HTTP serving
    backup = await mgr.require_http().backup()
    working = engineconf.base_config_xml(backup, mgr.readings.active_config)
    if not working:
        raise NoRunningConfigToSaveError()
    return backup, presetconf.apply_edits(working, realized_config({}, {}, mgr.readings.engine_snapshot()))


async def _restore(mgr: ConnectionManager, backup: bytes, working: bytes) -> bool:
    """Restore ``working`` as the daemon's config over ``backup``'s other members; answer whether it came back ready."""
    archive = presetzip.restore_zip_with_working(backup, working)
    mark = await settle.restart(mgr, lambda: mgr.require_http().restore(archive, "system"))
    return await settle.await_ready(mgr, mark)


def _values(xml: bytes, fields: list[str]) -> dict[str, str]:
    """Read each of ``fields`` off ``xml``, in form-field terms; a field the file does not set is absent.

    The network device is the one codec field read: its two attributes joined as ``presetconf`` writes and reads them.
    Any other field the file keeps through a codec rather than at one attribute raises ``UnknownFieldError``.
    """
    values: dict[str, str] = {}
    for field in fields:
        location = query.located().get(field)
        if location is Codec.NET_DEVICE:
            value = presetconf.read_config(xml).get(field)
        elif isinstance(location, Attr):
            element = xmledit.find_element(xml, location.tag)
            value = None if element is None else xmledit.get_attr(element.group(0), location.attr)
        else:
            raise UnknownFieldError(field=field)
        if value is not None:
            values[field] = value
    return values


async def _put_back(mgr: ConnectionManager, captured: bytes) -> bytes:
    """Restore ``captured``, await ready and answer the config file the daemon then holds."""
    await settle.await_serving(mgr)
    await _restore(mgr, await mgr.require_http().backup(), captured)
    backup = await mgr.require_http().backup()
    return engineconf.base_config_xml(backup, mgr.readings.active_config)


async def run[T](mgr: ConnectionManager, probe: dict[str, str], observe: Callable[[], Awaitable[T]]) -> Checked[T]:
    """Run ``observe`` on the daemon restored with ``probe``'s config fields written over its running config.

    The daemon is restored back to the config found, and read back, before this answers or raises.
    """
    async with serialized(mgr):
        backup, captured = await _running(mgr)
        mgr.presetops.persist_backup_for_apply(backup)
        before = _values(captured, list(probe))
        try:
            await _restore(mgr, backup, presetconf.apply_edits(captured, probe))
            answer = await observe()
        except BaseException:
            # The daemon may have taken the probe archive before the call failed or was canceled.
            try:
                await _put_back(mgr, captured)
            except Exception:
                log.exception("a check could not put the daemon's config back; the check's own error follows")
            raise
        after = _values(await _put_back(mgr, captured), list(probe))
    unrestored = [field for field in probe if after.get(field) != before.get(field)]
    return Checked(answer, Readback(restored=not unrestored, unrestored=unrestored))
