"""Station surface: deleting a station.

A station is a saved config preset. ``GET /api/preset/{name}`` previews one (``routes/config.py``); the delete sits
here, on the same path. It takes the daemon's mirror, the store file and every record kept under the name in one
operation (``presets/stationops.py``). The loaded station is deleted like any other: the active pointer clears and the
engine keeps running what it runs.
"""

from dataclasses import dataclass

from fastapi import APIRouter

from hqptuner.api import deps
from hqptuner.api.deps import HttpMgr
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
