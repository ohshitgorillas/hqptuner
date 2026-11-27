"""Station surface: deleting and saving a station.

A station is a saved config preset. ``GET /api/preset/{name}`` previews one (``routes/config.py``); the delete and the
save sit here, on the same path. A delete takes the daemon's mirror, the store file and every record kept under the
name in one operation (``presets/stationops.py``). The loaded station is deleted like any other: the active pointer
clears and the engine keeps running what it runs. A save is the Station builder's (``core/stationsave.py``), which
decides what it costs and answers whether the engine restarted. No route here idle-gates.
"""

from dataclasses import dataclass

from fastapi import APIRouter

from hqptuner.api import deps
from hqptuner.api.deps import HttpMgr
from hqptuner.api.errors import InvalidInputError, refuse
from hqptuner.api.models import StationSaveBody
from hqptuner.conf import engineconf
from hqptuner.core import stationsave
from hqptuner.core.stationsave import StationSaved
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
