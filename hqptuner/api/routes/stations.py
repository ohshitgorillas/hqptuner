"""Station surface: deleting and saving a station, and the builder's checks.

A station is a saved config preset. ``GET /api/preset/{name}`` previews one (``routes/config.py``); the delete and the
save sit here, on the same path. A delete takes the daemon's mirror, the store file and every record kept under the
name in one operation (``presets/stationops.py``). The loaded station is deleted like any other: the active pointer
clears and the engine keeps running what it runs. A save is the Station builder's (``core/stationsave.py``), which
decides what it costs and answers whether the engine restarted.

The builder's checks are ``POST`` routes under ``/station/checks``, never ``GET``: each restarts or rescans the daemon.
Each runs when called whatever is playing, restores what it changed and answers its result beside the readback
(``core/checks``). No route here idle-gates.
"""

from dataclasses import dataclass

from fastapi import APIRouter
from pydantic import BaseModel, Field

from hqptuner.api import deps
from hqptuner.api.deps import HttpMgr
from hqptuner.api.errors import InvalidInputError, refuse
from hqptuner.api.models import StationSaveBody
from hqptuner.conf import engineconf
from hqptuner.core import stationsave
from hqptuner.core.checks import limitchecks, netchecks, usbcheck
from hqptuner.core.checks.checkbracket import Checked
from hqptuner.core.checks.rescanbracket import Rescanned
from hqptuner.core.stationsave import StationSaved
from hqptuner.engine.devicecaps import DeviceCaps
from hqptuner.presets import stationops

router = APIRouter(prefix="/api")


@dataclass(frozen=True)
class StationDeleted:
    """``DELETE /api/preset/{name}``: the name the store held the station under."""

    deleted: str


# `:path` for the reason ``GET /preset/{name:path}`` takes it: the segment the two routes share is read the same way.
@router.delete("/preset/{name:path}")
async def delete_station(name: str, manager: HttpMgr) -> StationDeleted:
    """Delete a station and every record kept under its name; 404 when no station holds the name.

    The daemon's mirror goes first, so a daemon failure answers and changes nothing local.
    """
    with deps.preset_refusals():
        return StationDeleted(await stationops.delete_station(manager, name))


@router.put("/preset/{name:path}")
async def save_station(name: str, body: StationSaveBody, manager: HttpMgr) -> StationSaved:
    """Save a station under ``name``, answering the name it is kept under and whether the engine restarted.

    422 for a name the store refuses, an answer that is not a config field or an override outside its domain; 404 for
    a source it does not hold. A daemon failure answers as a preset load does.
    """
    try:
        engineconf.validate_overrides(body.hardware or {})
    except ValueError as exc:
        raise refuse(InvalidInputError(error=exc)) from exc
    with deps.preset_refusals():
        return await stationsave.save_station(
            manager, name, source=body.source or None, answers=body.answers, hardware=body.hardware
        )


class Ipv6CheckBody(BaseModel):
    """Carry the NAA listing the IPv6 check looks for after the daemon restarts with IPv6 on."""

    naa: str = Field(min_length=1)


class UsbListingsBody(BaseModel):
    """Carry the backend whose device listings the check compares, and the two listings of the one device."""

    backend: str = Field(min_length=1)
    first: str = Field(min_length=1)
    second: str = Field(min_length=1)


class DeviceCheckBody(BaseModel):
    """Carry the backend and the device the station's limit checks restart the daemon on."""

    backend: str = Field(min_length=1)
    device: str = Field(min_length=1)


@router.post("/station/checks/refresh-devices")
async def refresh_devices(manager: HttpMgr) -> Rescanned[list[netchecks.Listing]]:
    """Rescan the daemon's devices and answer the network listings it then offers.

    The rescan stops the engine; the live settings it dropped are put back and ``restored`` reports each readback
    (``null`` when the engine's chain is unknown and there was nothing to put back).
    """
    with deps.preset_refusals():
        return await netchecks.bring_up(manager)


@router.post("/station/checks/ipv6")
async def check_ipv6(body: Ipv6CheckBody, manager: HttpMgr) -> Checked[bool]:
    """Restart the daemon with IPv6 on and answer whether the NAA stays listed (``true``: keep IPv6 on).

    Two restarts: the daemon is restored to the config it had, and ``readback`` says it reads it again.
    """
    with deps.preset_refusals():
        return await netchecks.ipv6(manager, body.naa)


@router.post("/station/checks/usb-listings")
async def check_usb_listings(body: UsbListingsBody, manager: HttpMgr) -> Rescanned[usbcheck.Verdict]:
    """Rescan the daemon's devices and answer the verdict on two listings of one device.

    422 for a backend that has no device listings.
    """
    with deps.preset_refusals():
        try:
            return await usbcheck.usb_listings(manager, body.backend, body.first, body.second)
        except usbcheck.NoDeviceFieldError as exc:
            raise refuse(InvalidInputError(error=exc)) from exc


@router.post("/station/checks/connection")
async def check_connection(body: DeviceCheckBody, manager: HttpMgr) -> Checked[DeviceCaps | None]:
    """Restart the daemon on the backend and device and answer the PCM and DSD rates the device announces.

    ``answer`` is ``null`` when the device announced nothing. Two restarts: the daemon is restored to the config it
    had, and ``readback`` says it reads it again. 422 for a backend or device the check cannot write.
    """
    with deps.preset_refusals():
        try:
            return await limitchecks.connection(manager, body.backend, body.device)
        except limitchecks.DeviceNotCheckableError as exc:
            raise refuse(InvalidInputError(error=exc)) from exc


@router.post("/station/checks/dsd48")
async def check_dsd48(body: DeviceCheckBody, manager: HttpMgr) -> Checked[limitchecks.Dsd48]:
    """Restart the daemon on the backend and device and answer whether the device announces a 48k-family DSD rate.

    ``answer`` is ``yes``, ``no`` or ``nothing`` (the device announced nothing). Two restarts, restored and read back
    as the connection check's are. 422 for a backend or device the check cannot write.
    """
    with deps.preset_refusals():
        try:
            return await limitchecks.dsd48(manager, body.backend, body.device)
        except limitchecks.DeviceNotCheckableError as exc:
            raise refuse(InvalidInputError(error=exc)) from exc
