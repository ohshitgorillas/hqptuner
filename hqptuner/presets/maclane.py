"""The preset lane's half that only a Mac daemon has, which serves no ``/restore``, and an uploaded backup's restore.

A preset is loaded through the daemon's own forms (``lanes/http/macload.py``) and put into HQPlayer's profile list by
the daemon itself (``lanes/http/profilelist.py``). ``presetlane`` runs both where the restore stands elsewhere, and
takes a preset's preview from here on every platform.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from functools import partial
from typing import TYPE_CHECKING

from defusedxml.ElementTree import fromstring

from hqptuner.conf import presetconf, presetzip
from hqptuner.conf.engineconf import UnreadableArchiveError
from hqptuner.conf.mac import macform, outputdevice, ownelements
from hqptuner.conf.xmledit import ROOT, GroundingError, NoRootElementError
from hqptuner.lanes import archivesource, settle
from hqptuner.lanes.http import devices, macload, profilelist
from hqptuner.lanes.http.macconfig import running_config
from hqptuner.lanes.http.restore import RestoreOutcome, RestoreResult
from hqptuner.lanes.live import overrides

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


def audible(mgr: ConnectionManager, name: str, working: bytes) -> bytes:
    """Return the running config ``working`` as preset ``name`` stores it.

    A daemon that could not find the output device runs on another, and that one stays out of the preset
    (``store.preferreddevices``). A preset stored before keeps its own matrix profiles, which no load brings to the
    daemon, and its own speaker settings while the ones its load left are still running (``store.leftspeakers``). The
    profiles go in last, so that the running post-processing is not filled into them.
    """
    ops = mgr.presetops
    xml = presetconf.apply_edits(ops.devices.restored(working), overrides.live_overrides(mgr))
    if not ops.store.exists(name):
        return xml
    own = ops.store.read(name)
    if ops.speakers.still_left(name, working):
        xml = ownelements.with_own_speakers(xml, own)
    return ownelements.with_own_profiles(xml, own)


def previewed(mgr: ConnectionManager, xml: bytes) -> dict[str, str]:
    """Return the settings the preset ``xml`` holds, in form-field terms; on a Mac daemon its CoreAudio ones too.

    The CoreAudio device goes by name, as a load takes it: the value the daemon's page lists it under. It reads as empty
    when the page does not list it, since the saved id may stand for another device by now.
    """
    fields = presetconf.read_config(xml)
    if not archivesource.is_mac(mgr.readings.info):
        return fields
    own = {name: value for name, value in macform.read_fields(xml).items() if name.startswith("coreaudio_")}
    listed = devices.labels(mgr.readings.config_form, macform.COREAUDIO_DEVICE)
    if own and listed is not None:
        identity = outputdevice.read_identity(xml, macform.COREAUDIO_DEVICE)
        value = outputdevice.listed_value(identity, own.get(macform.COREAUDIO_DEVICE, ""), listed)
        own[macform.COREAUDIO_DEVICE] = value if value is not None and value in listed else ""
    return {**fields, **own}


async def mirror(mgr: ConnectionManager, name: str) -> bool:
    """Have the daemon save its running config under ``name`` in its own profile list; whether that landed."""
    landed = await profilelist.replace(mgr, name)
    if not landed:
        log.warning("HQPlayer's own profile list was not updated for preset %r", name)
    return landed


def _drop_active(mgr: ConnectionManager) -> None:
    store = mgr.presetops.store
    if store.active is not None:
        store.set_active(None)


async def send(mgr: ConnectionManager, name: str, xml: bytes) -> PresetLoad:
    """Make the stored preset ``xml`` the running config; the answer names it only when it landed.

    From the first post until the file read back holds the preset, the running config is a mix of two, and an auto-save
    would write that into whichever preset is active. So none is, and the caller makes one so once this landed. A
    load that fails before any post leaves the one before it active.
    """
    mgr.presetops.persist_backup_for_load(await archivesource.settings_archive(mgr), name)
    result = await macload.send_config(mgr, xml, posting=partial(_drop_active, mgr))
    if result.outcome is not RestoreOutcome.APPLIED:
        log.warning("preset %r did not load: %s", name, result)
        # the posts restarted the daemon all the same, so what was read before them is the previous engine's
        await settle.resync_engine_state(mgr)
        await mgr.refresh_http_forms()
        return PresetLoad("", result)
    # before the preset is active, so that no auto-save can take the speaker settings left running for its own
    mgr.presetops.speakers.record(name, running_config(await archivesource.settings_archive(mgr)))
    return PresetLoad(name, result)


def uploaded_config(data: bytes) -> bytes:
    """Return the config an uploaded settings backup holds: the archive's working one, or a bare upload itself.

    The form takes what a config leaves out for off, so anything but a whole ``hqplayerd`` document would be posted as
    a config with every box off. The parse judges the bytes and never rewrites them. Raises ``GroundingError`` or
    another ``ValueError``, ``ParseError`` or ``LookupError``, each with a message for the user.
    """
    xml = _archived_config(data) if presetzip.is_archive(data) else data
    xml.decode()  # the readers of the config take it for UTF-8, whatever encoding it declares
    if fromstring(xml).tag != ROOT:
        raise NoRootElementError()
    return xml


def _archived_config(data: bytes) -> bytes:
    try:
        return running_config(data)
    except GroundingError:
        raise
    except presetzip.ARCHIVE_FAULTS as exc:
        raise UnreadableArchiveError(data) from exc


async def restore(mgr: ConnectionManager, xml: bytes) -> RestoreResult:
    """Make ``xml``, the config of an uploaded settings backup, the running one, and say what did not land.

    No preset is active from the first post on, for the reason ``send`` gives. Once the restore landed and the engine
    was read again, the one that was active before is active again, unless it was deleted meanwhile.
    """
    store = mgr.presetops.store
    previous = store.active
    mgr.presetops.persist_backup_for_restore(await archivesource.settings_archive(mgr), held=False)
    result = await macload.send_config(mgr, xml, posting=partial(_drop_active, mgr))
    if result.outcome is not RestoreOutcome.APPLIED:
        log.warning("an uploaded settings backup did not land: %s", result)
    # the posts restarted the daemon, so what was read before them is the previous engine's
    await settle.resync_engine_state(mgr)
    await mgr.refresh_http_forms()
    if result.outcome is RestoreOutcome.APPLIED and previous is not None and store.exists(previous):
        store.set_active(previous)
    return result
