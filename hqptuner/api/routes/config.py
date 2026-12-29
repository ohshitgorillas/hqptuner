"""Configuration surface — /config form, preset previews, device refresh, backup, state export, engine, restore.

Every route but the state export needs the daemon's 8088 management lane, so takes ``HttpMgr``; the state export reads
only HQPTuner's own files and log, so takes ``Cfg`` and answers without credentials.
"""

import hashlib
import logging
from dataclasses import dataclass
from typing import Annotated
from xml.etree.ElementTree import ParseError

import httpx
from fastapi import APIRouter, File, Request, Response, UploadFile
from pydantic import Field

from hqptuner import logbuffer
from hqptuner.api import deps
from hqptuner.api.deps import Cfg, HttpMgr
from hqptuner.api.errors import ControlFailedError, ErrorBody, InvalidInputError, refuse
from hqptuner.api.models import EngineBody
from hqptuner.conf import presetzip
from hqptuner.conf.engineconf import UnreadableArchiveError
from hqptuner.conf.httpforms import FormField
from hqptuner.conf.xmledit import GroundingError
from hqptuner.core import engineread
from hqptuner.core.applyops import EngineApplyResult
from hqptuner.core.manager import ConnectionManager
from hqptuner.engine.controlerrors import ControlError
from hqptuner.engine.devicecaps import DeviceCaps
from hqptuner.lanes import archivesource, rescan, settle
from hqptuner.lanes.http.restore import RestoreResult
from hqptuner.lanes.live import overrides
from hqptuner.presets import fileconfig, maclane, presetlane
from hqptuner.presets.presetlane import PresetOption
from hqptuner.presets.store.descriptions import DescriptionError, DescriptionStore
from hqptuner.presets.store.export import state_archive

log = logging.getLogger(__name__)

router = APIRouter(prefix="/api")


@dataclass(frozen=True)
class PresetChoice:
    """The preset picker as the form renders it: the selected preset and every option, "(no preset)" first."""

    value: str
    options: list[PresetOption]


@dataclass(frozen=True)
class ConfigView:
    """``GET /api/config`` data: the /config form's fields beside HQPTuner's presets and the running config."""

    fields: list[FormField]
    profiles: PresetChoice
    active: str
    autosave: bool
    file: dict[str, str]
    # What the selected output device announced it can carry, or null when
    # nothing is known about it. The rate menus gray against this; null grays
    # nothing.
    device_caps: DeviceCaps | None


@dataclass(frozen=True)
class EngineReading:
    """``GET /api/engine``: the hardware-acceleration attributes, and the active preset snapshot they were read from."""

    engine: dict[str, str]
    active_config: str | None


@dataclass(frozen=True)
class PresetPreview:
    """``GET /api/preset/{name}``: a preset's saved settings in form-field terms, under the name that was asked for."""

    name: str
    config: dict[str, str]


@dataclass(frozen=True)
class RestoreAnswer:
    """``POST /api/restore``: how many bytes of the upload were taken, and what a Mac daemon's forms made of it.

    ``persistent`` is left out on every other platform, where a restore that fails is refused.
    """

    bytes: int
    persistent: Annotated[RestoreResult | None, Field(exclude_if=lambda result: result is None)] = None


class ReadPresetFailedError(ErrorBody):
    """A preset preview's read failed on the wire, naming the underlying error."""

    code = "daemon_read_failed"

    def __init__(self, *, error: Exception) -> None:
        """Render the wording naming the ``error`` that stopped the read."""
        super().__init__(f"Reading the preset failed: {error}")


class DeviceRefreshFailedError(ErrorBody):
    """A device rescan failed on the wire, naming the underlying error."""

    code = "daemon_read_failed"

    def __init__(self, *, error: Exception) -> None:
        """Render the wording naming the ``error`` that stopped the refresh."""
        super().__init__(f"Refreshing the device list failed: {error}")


class BackupFailedError(ErrorBody):
    """A settings-archive backup failed on the wire, naming the underlying error."""

    code = "daemon_write_failed"

    def __init__(self, *, error: Exception) -> None:
        """Render the wording naming the ``error`` that stopped the backup."""
        super().__init__(f"Reading HQPlayer's settings backup failed: {error}")


class ReadEngineFailedError(ErrorBody):
    """A hardware-acceleration attribute read failed on the wire, naming the underlying error."""

    code = "daemon_read_failed"

    def __init__(self, *, error: Exception) -> None:
        """Render the wording naming the ``error`` that stopped the read."""
        super().__init__(f"Reading the engine settings failed: {error}")


class NoEngineOverridesError(ErrorBody):
    """An engine-attribute apply named no overrides at all."""

    code = "nothing_staged"

    def __init__(self) -> None:
        """Render the fixed wording; this template carries no interpolated fact."""
        super().__init__("no engine overrides given")


# The sentence an engine-attribute apply that failed answers with, whichever error stopped it.
_ENGINE_APPLY_FAILED = "Applying the engine settings failed: {error}"


class EngineApplyFailedError(ErrorBody):
    """An engine-attribute apply failed on the wire, naming the underlying error."""

    code = "daemon_write_failed"

    def __init__(self, *, error: Exception) -> None:
        """Render the wording naming the ``error`` that stopped the apply."""
        super().__init__(_ENGINE_APPLY_FAILED.format(error=error))


class EngineControlFailedError(ControlFailedError):
    """A Control API error that stopped an engine-attribute apply, under the error's own code."""

    template = _ENGINE_APPLY_FAILED


class ArchiveUnreadableError(ErrorBody):
    """A restore upload is a zip that will not list or decompress, whose own message is the whole refusal.

    A client error: the file is the user's, so it answers ``invalid_input``, not ``archive_unreadable`` (a 500, for an
    archive the daemon served).
    """

    code = "invalid_input"

    def __init__(self, *, error: Exception) -> None:
        """Render ``error``'s own message, naming no further fact."""
        super().__init__(str(error))


class RestoreUploadTooLargeError(ErrorBody):
    """A restore upload is larger than a settings file can be."""

    code = "invalid_input"

    def __init__(self) -> None:
        """Render the fixed wording; this template carries no interpolated fact."""
        super().__init__("The settings file is too large to restore.")


class ArchiveTooLargeError(ErrorBody):
    """A restore archive declares more decompressed bytes than a settings archive can hold."""

    code = "invalid_input"

    def __init__(self) -> None:
        """Render the fixed wording; this template carries no interpolated fact."""
        super().__init__("The settings file holds more data than a settings file can.")


class ArchiveMemberNameError(ErrorBody):
    """A restore archive holds a file a settings backup does not."""

    code = "invalid_input"

    def __init__(self) -> None:
        """Render the fixed wording; this template carries no interpolated fact."""
        super().__init__("The settings file holds a file that does not belong in a settings backup.")


class RestoreFailedError(ErrorBody):
    """A restore upload failed on the wire, naming the underlying error."""

    code = "daemon_write_failed"

    def __init__(self, *, error: Exception) -> None:
        """Render the wording naming the ``error`` that stopped the restore."""
        super().__init__(f"Restoring the settings failed: {error}")


@router.get("/config")
def config(manager: HttpMgr) -> deps.Snapshot[ConfigView]:
    """Return the /config form joined with HQPTuner's preset list, the running config, and the output device's caps.

    Needs credentials — without them the 8088 lane does not exist and the route 503s.
    """
    form = deps.ensure_form(manager.readings.config_form, manager.readings.config_error)
    # `profiles` and `active` come from HQPTuner's own preset store — the source of
    # truth — not the daemon's (unreliable) profile subsystem, which under our
    # restore-only model always reports [default].
    #
    # `file` is the RUNNING configuration, which is the XML overlaid with whatever
    # the live lane has changed since it was written (lanes/live/routing.py): a
    # live-routed filter/dither/mode edit never touches the file, so the file alone
    # would report a setting the engine stopped using. The frontend grounds the
    # affected controls here, so a dropdown shows what is actually playing and
    # selecting the previous value still reads as a change.
    presets = manager.presetops.presets()
    view = ConfigView(
        fields=form["fields"],
        profiles=PresetChoice(value=presets.value, options=presets.options),
        active=presets.active,
        autosave=presets.autosave,
        file={**(manager.readings.file_config or {}), **overrides.live_overrides(manager)},
        device_caps=manager.readings.device_caps,
    )
    return deps.snapshot(manager, view)


# `:path` rather than the default convertor, which is `[^/]+` and so cannot match
# an EMPTY segment: the picker's "(no preset)" option carries the empty name and
# must reach this route. A name with a slash in it still 404s, from
# store.presets' own validation, which is where that check belongs.
@router.get("/preset/{name:path}")
async def preset(name: str, manager: HttpMgr) -> PresetPreview:
    """Read a preset's saved settings from its snapshot without loading it.

    The editor previews these when the user picks a preset, before any apply. The empty name is "(no preset)" and
    previews the running config.
    """
    try:
        return PresetPreview(name, await presetlane.read(manager, name))
    except (ControlError, httpx.HTTPError) as exc:
        raise refuse(ReadPresetFailedError(error=exc)) from exc


@dataclass(frozen=True)
class RescanAnswer:
    """A device rescan as the page reads it: ``warning`` says, only when it happened, that live settings were lost."""

    restored: dict[str, str]
    warning: str | None = None


@router.post("/config/refresh", response_model_exclude_none=True)
async def config_refresh(manager: HttpMgr) -> RescanAnswer:
    """Re-scan output devices on the daemon and refetch the config forms.

    A device that was absent (a powered-off NAA endpoint) appears in the dropdown afterwards.
    """
    try:
        report = await engineread.refresh_devices(manager)
    except (ControlError, httpx.HTTPError) as exc:
        raise refuse(DeviceRefreshFailedError(error=exc)) from exc
    return RescanAnswer(report.restored, rescan.WARNINGS.get(report.replay))


@router.get("/backup")
async def backup(manager: HttpMgr, request: Request) -> Response:
    """Return the daemon's settings archive as a zip download, carrying HQPTuner's profile descriptions.

    The descriptions ride as one extra member (``presetzip.DESCRIPTIONS_MEMBER``) so the download is the whole of
    what the user has here, not the daemon's half of it; every daemon member is copied byte-for-byte, so the archive
    still restores anywhere. A store with nothing in it adds no member.
    """
    try:
        data = await manager.presetops.backup()
    except (ControlError, httpx.HTTPError) as exc:
        raise refuse(BackupFailedError(error=exc)) from exc
    store: DescriptionStore = request.app.state.descriptions
    try:
        data = presetzip.embed_descriptions(data, store.export_bytes())
    except DescriptionError as exc:
        # An unreadable store is not a reason to withhold the daemon's own backup.
        log.warning("descriptions not carried in backup: %s", exc)
    return Response(
        content=data,
        media_type="application/zip",
        headers={"Content-Disposition": 'attachment; filename="hqplayer-settings.zip"'},
    )


@router.get("/state-export")
def state_export(cfg: Cfg) -> Response:
    """Return HQPTuner's own stores, the debug log and the recent log lines as a zip download.

    A plain ``def``, so the disk reads run on the threadpool rather than the event loop.
    """
    return Response(
        content=state_archive(cfg, logbuffer.RECENT.lines()),
        media_type="application/zip",
        headers={"Content-Disposition": 'attachment; filename="hqptuner-state.zip"'},
    )


@router.get("/engine")
async def engine_get(manager: HttpMgr) -> EngineReading:
    """Return the hardware-acceleration attributes, read out of a fresh backup, and the active preset snapshot's name.

    They are not on any form, so this costs a backup fetch — read on demand, never per poll.
    """
    try:
        engine = await fileconfig.read_engine(manager)
    except UnreadableArchiveError as exc:
        raise refuse(ArchiveUnreadableError(error=exc)) from exc
    except (ControlError, httpx.HTTPError) as exc:
        raise refuse(ReadEngineFailedError(error=exc)) from exc
    return EngineReading(engine, manager.readings.active_config)


@router.post("/engine")
async def engine_apply(body: EngineBody, manager: HttpMgr) -> deps.WithAutosave[EngineApplyResult]:
    """Write hardware-acceleration attributes by editing the backup archive and restoring it, then auto-save.

    400 with no overrides, 422 when one is not a valid engine attribute, 502 when the daemon fails the write. The
    restore restarts the daemon and interrupts playback — the user's call, never refused for it.
    """
    if not body.overrides:
        raise refuse(NoEngineOverridesError())
    async with manager.applyops.write_lock:
        try:
            result = await manager.applyops.apply_engine(body.overrides, all_presets=body.all_presets)
        except ValueError as exc:
            raise refuse(InvalidInputError(error=exc)) from exc
        except ControlError as exc:
            raise refuse(EngineControlFailedError(error=exc)) from exc
        except httpx.HTTPError as exc:
            raise refuse(EngineApplyFailedError(error=exc)) from exc
        return await deps.with_autosave(result, manager, mirror=result.verified.applied)


def _refuse_unfit_archive(data: bytes) -> None:
    """Refuse an archive upload that declares more than its ceilings or holds a member a backup does not have."""
    members = presetzip.list_members(data)
    if not presetzip.check_sizes(members).ok:
        raise refuse(ArchiveTooLargeError())
    if presetzip.check_names([member.filename for member in members]).refused:
        raise refuse(ArchiveMemberNameError())


async def _read_upload(cfgfile: UploadFile) -> bytes:
    """Return the upload's bytes, refusing one past ``RESTORE_UPLOAD_CEILING`` without reading past it."""
    limit = presetzip.RESTORE_UPLOAD_CEILING
    if cfgfile.size is not None and cfgfile.size > limit:
        raise refuse(RestoreUploadTooLargeError())
    data = await cfgfile.read(limit + 1)
    if len(data) > limit:
        raise refuse(RestoreUploadTooLargeError())
    return data


async def _push(manager: ConnectionManager, data: bytes) -> None:
    """Send the upload to ``POST /restore`` as it is, and wait for the daemon to come back."""
    mark = settle.mark_connect(manager)
    await settle.restore(manager, data, mark=mark)
    # The restore restarted the daemon under us. Answering here would report a restore
    # done while both lanes are still down, and the page would read Unreachable a moment
    # after being told it succeeded; the answer waits for the daemon to come back whole.
    await settle.await_ready(manager, mark)


def _mac_config(data: bytes) -> bytes:
    """Return the config the upload holds, refusing one that is not whole: a Mac daemon never judges it itself."""
    try:
        return maclane.uploaded_config(data)
    except (ParseError, ValueError, LookupError) as exc:
        raise refuse(InvalidInputError(error=exc)) from exc


async def _restore(manager: ConnectionManager, data: bytes, mac_config: bytes | None) -> RestoreResult | None:
    """Make the upload the running config: ``mac_config`` through a Mac daemon's forms, or ``data`` on any other."""
    try:
        if mac_config is not None:
            return await maclane.restore(manager, mac_config)
        await _push(manager, data)
    except GroundingError as exc:
        raise refuse(InvalidInputError(error=exc)) from exc
    except (ControlError, httpx.HTTPError) as exc:
        raise refuse(RestoreFailedError(error=exc)) from exc
    return None


@router.post("/restore")
async def restore(cfgfile: Annotated[UploadFile, File()], manager: HttpMgr, request: Request) -> RestoreAnswer:
    """Restore a user-uploaded settings archive, recording its name, size, and SHA-256 first.

    The daemon self-restarts on it, interrupting playback. The one thing taken out of the archive first is
    HQPTuner's own descriptions member, which ``GET /api/backup`` put there: it is folded into this install's store
    and never handed to hqplayerd, which did not write it and has no idea what it is. Everything else — including a
    bare XML upload, which is not an archive at all — reaches the daemon exactly as the user sent it, except on a Mac.

    A Mac daemon takes no archive. The upload's working config is posted through its ``/config`` and ``/matrix`` forms
    instead, and the rest of the archive stays out: speaker settings, saved matrix profiles, HQPlayer's own presets
    and filter files are left as they are there. An upload without a whole config is refused with 422 there,
    and one whose settings did not all land answers 200 with what was left behind.
    """
    data = await _read_upload(cfgfile)
    manager.audit.restore_upload(cfgfile.filename or "", len(data), hashlib.sha256(data).hexdigest())
    # a bare XML upload is not an archive and carries no descriptions: checked, not caught
    taken: tuple[bytes, bytes | None] = (data, None)
    if presetzip.is_archive(data):
        try:
            _refuse_unfit_archive(data)
            taken = presetzip.take_descriptions(data)
        except UnreadableArchiveError as exc:
            raise refuse(ArchiveUnreadableError(error=exc)) from exc
    data, carried = taken
    mac_config = _mac_config(data) if archivesource.is_mac(manager.readings.info) else None
    if carried is not None:
        store: DescriptionStore = request.app.state.descriptions
        try:
            store.merge(carried)
        except DescriptionError as exc:
            # A restore is about the daemon's config; descriptions we cannot read are a note in the log, not a 4xx
            # in front of the user's restore.
            log.warning("carried descriptions not restored: %s", exc)
    async with manager.applyops.write_lock:
        persistent = await _restore(manager, data, mac_config)
    return RestoreAnswer(len(data), persistent)
