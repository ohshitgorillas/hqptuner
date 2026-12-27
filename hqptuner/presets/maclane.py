"""The preset lane's half that only a Mac daemon has, which serves no ``/restore``.

A preset is loaded through the daemon's own forms (``lanes/http/macload.py``) and put into HQPlayer's profile list by
the daemon itself (``lanes/http/profilelist.py``). ``presetlane`` runs both where the restore stands elsewhere.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import TYPE_CHECKING

from hqptuner.lanes import archivesource, settle
from hqptuner.lanes.http import macload, profilelist
from hqptuner.lanes.http.restore import RestoreOutcome, RestoreResult

if TYPE_CHECKING:  # avoid a circular import at runtime
    from hqptuner.core.manager import ConnectionManager

log = logging.getLogger(__name__)


@dataclass(frozen=True)
class PresetLoad:
    """A preset load's answer: the preset now active, empty for none, and what a Mac daemon's forms made of it.

    ``persistent`` is None on every other platform, where a load that fails raises.
    """

    name: str
    persistent: RestoreResult | None = None


async def mirror(mgr: ConnectionManager, name: str) -> bool:
    """Have the daemon save its running config under ``name`` in its own profile list; whether that landed."""
    landed = await profilelist.replace(mgr, name)
    if not landed:
        log.warning("HQPlayer's own profile list was not updated for preset %r", name)
    return landed


async def send(mgr: ConnectionManager, name: str, xml: bytes) -> PresetLoad:
    """Make the stored preset ``xml`` the running config; the answer names it only when it landed.

    From the first post until the file read back holds the preset, the running config is a mix of two, and an auto-save
    would write that into whichever preset is active. So none is, and the caller makes one so once this landed. A
    load that fails before any post leaves the one before it active.
    """
    store = mgr.presetops.store

    def drop_active() -> None:
        if store.active is not None:
            store.set_active(None)

    mgr.presetops.persist_backup_for_load(await archivesource.settings_archive(mgr), name)
    result = await macload.send_config(mgr, xml, posting=drop_active)
    if result.outcome is not RestoreOutcome.APPLIED:
        log.warning("preset %r did not load: %s", name, result)
        # the posts restarted the daemon all the same, so what was read before them is the previous engine's
        await settle.resync_engine_state(mgr)
        await mgr.refresh_http_forms()
        return PresetLoad("", result)
    return PresetLoad(name, result)
