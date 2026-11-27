"""Deleting or renaming a station: every record kept under its name goes, or moves, in one operation.

A station is a saved config preset. Its records are the daemon's ``data/cfgs/<name>.xml`` mirror, the store file, the
live snapshots, the listening mode and the auto-pilot record. The matrix profile membership lives in the store file
and goes with it. A station saved later under the same name starts empty.

A matrix profile's description is keyed by profile name for the whole install (``DescriptionStore``), not by station,
so a station delete touches no description.

The mirror goes first because ``presetlane.migrate_once`` imports any daemon mirror the store lacks: a mirror left
behind brings the deleted station back on the next start. The delete is the daemon's ``POST /config/profile/delete``.
hqplayerd's own readme and manual do not document that route, so there is no documented restart for it. It is observed
to delete cleanly, the restarts belonging to ``profile/load`` and ``/restore``, and this operation sends neither.

Deleting the loaded station proceeds like any other: the store clears the active pointer, nothing is restored and the
engine keeps running what it runs, unattributed (``presetlane.unload``).

A rename moves the same records to the new name. The old mirror goes first, for the delete's reason, and the new name's
mirror rides the next restore that happens anyway, as a save's does. Renaming the loaded station keeps it loaded under
the new name, and the rename itself sends no restore and no restart.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from hqptuner.conf import presetzip
from hqptuner.errors import HQPTunerError
from hqptuner.presets.store.presets import PresetNotFoundError, canonical_name

if TYPE_CHECKING:
    from hqptuner.presets import PresetManager


class MirrorNotRemovedError(HQPTunerError):
    """The daemon answered the mirror's delete and still lists the mirror in its settings archive."""

    code = "daemon_write_failed"

    def __init__(self, *, name: str) -> None:
        """Render the wording naming the station whose mirror is still on the daemon."""
        super().__init__(f"HQPlayer still holds a profile named {name!r} after the delete")


async def _remove_mirror(mgr: PresetManager, name: str) -> None:
    """Delete the daemon's mirror of ``name``, when its archive holds one, and confirm by a second archive read."""
    http = mgr.require_http()
    if name not in presetzip.snapshot_members(await http.backup()):
        return
    await http.post_profile("delete", profile=name)
    if name in presetzip.snapshot_members(await http.backup()):
        raise MirrorNotRemovedError(name=name)


async def delete_station(mgr: PresetManager, name: str) -> str:
    """Remove the station ``name`` and every record kept under its name, returning the name it was keyed under.

    Raises ``PresetNotFoundError`` for a station the store does not hold, before anything is touched. A daemon failure
    on the mirror raises and leaves every local record in place. The store file goes last, so a failure after the
    mirror leaves the station listed rather than its records orphaned under a name a later save would pick up.
    """
    name = canonical_name(name)
    ops = mgr.presetops
    if not ops.store.exists(name):
        raise PresetNotFoundError(name=name)
    await _remove_mirror(mgr, name)
    ops.live_presets.drop_station(name)
    ops.matrix_modes.remove(name)
    ops.autopilot.remove_preset(name)
    ops.store.delete(name)
    return name


async def rename_station(mgr: PresetManager, name: str, new_name: str) -> str:
    """Move the station ``name`` and every record kept under its name to ``new_name``, returning its new key.

    Raises ``PresetNotFoundError`` for a station the store does not hold and the store's own refusal for a name it will
    not take, both before anything is touched. A daemon failure on the old mirror raises before any local record
    moves. A station already held under ``new_name`` is deleted first, so nothing of it survives under the new name.
    The same name changes nothing. The store file moves first, so a refusal there leaves the other records where they
    were.
    """
    name = canonical_name(name)
    ops = mgr.presetops
    if not ops.store.exists(name):
        raise PresetNotFoundError(name=name)
    new_name = ops.store.save_name(new_name)
    if new_name == name:
        return name
    await _remove_mirror(mgr, name)
    if ops.store.exists(new_name):
        await delete_station(mgr, new_name)
    ops.store.rename(name, new_name)
    ops.live_presets.move_station(name, new_name)
    ops.matrix_modes.move(name, new_name)
    ops.autopilot.move_preset(name, new_name)
    return new_name
