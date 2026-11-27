"""Saving a station from the Station builder.

A New station is the realized running config, as ``presetlane.save`` builds it, with the builder's answers written over
it. A saved station is its saved file with the answers written over it. Either lands in the store under the typed name.
When the station the builder started from carries another name, ``stationops.rename_station`` runs first, so nothing is
left under the old name.

What a save costs is one pure decision (``cost_of``) and the orchestrator executes it. A station that is not loaded
writes the store only: no restore, no restart, and the active pointer stays where it was. The loaded station is saved
the same way and then loaded through ``presetlane.load``, the one restart, so the engine runs the saved station. A
daemon failure during that load raises for the route; the store write already landed and stays.

Hardware answers are ``<engine>`` attribute overrides, written into every stored station (``core.stationhardware``).
They cost one restart and never two: the loaded station's own file carries them into its load, and any other save whose
answers differ from the running config's ``<engine>`` hands them to ``ApplyOps.apply_engine``. Answers equal to the
running config restart nothing and are still written into every stored station that holds something else.
"""

from __future__ import annotations

import enum
from dataclasses import dataclass
from typing import TYPE_CHECKING

from hqptuner.conf import engineconf, presetconf
from hqptuner.core import stationhardware
from hqptuner.lanes import settle
from hqptuner.presets import fileconfig, presetlane, stationops
from hqptuner.presets.presetlane import NoRunningConfigToSaveError
from hqptuner.presets.realized import realized_config
from hqptuner.presets.store.presets import canonical_name

if TYPE_CHECKING:
    from hqptuner.core.manager import ConnectionManager


class Cost(enum.Enum):
    """What a save costs the running engine."""

    STORE_ONLY = "store_only"
    LOAD = "load"
    HARDWARE_RESTART = "hardware_restart"


@dataclass(frozen=True)
class StationSaved:
    """A station save that reached the store: the name it is kept under and whether the engine restarted."""

    name: str
    restarted: bool


def cost_of(*, loaded: bool, hardware_changed: bool) -> Cost:
    """Decide what a save costs: the loaded station loads, changed Hardware restarts, anything else stores only."""
    if loaded:
        return Cost.LOAD
    return Cost.HARDWARE_RESTART if hardware_changed else Cost.STORE_ONLY


async def _running_config(mgr: ConnectionManager) -> bytes:
    """Return the realized running config, as ``presetlane.save`` stores it; raise when the daemon holds none."""
    await settle.await_serving(mgr)  # the daemon restarts on every load and restore; backup() needs HTTP serving
    working = engineconf.base_config_xml(await mgr.require_http().backup(), mgr.readings.active_config)
    if not working:
        raise NoRunningConfigToSaveError()
    return presetconf.apply_edits(working, realized_config({}, {}, mgr.readings.engine_snapshot()))


async def _base(mgr: ConnectionManager, source: str | None) -> bytes:
    """Return the file the answers are written over: station ``source``'s, or the running config for a New one."""
    return await _running_config(mgr) if source is None else mgr.presetops.store.read(source)


async def _hardware_differs(mgr: ConnectionManager, hardware: dict[str, str]) -> bool:
    """Whether any override differs from the running config's ``<engine>`` attributes; reads nothing for none."""
    if not hardware:
        return False
    running = await fileconfig.read_engine(mgr)
    return any(running.get(attr) != value for attr, value in hardware.items())


async def _execute(mgr: ConnectionManager, cost: Cost, name: str, hardware: dict[str, str]) -> None:
    """Carry out what the save costs after the store holds the station."""
    if cost is Cost.LOAD:
        await presetlane.load(mgr, name)
    elif cost is Cost.HARDWARE_RESTART:
        await mgr.applyops.apply_engine(hardware)


async def save_station(
    mgr: ConnectionManager,
    name: str,
    *,
    source: str | None,
    answers: dict[str, str],
    hardware: dict[str, str] | None = None,
) -> StationSaved:
    """Save the station ``name``, from the saved station ``source`` or, when ``source`` is ``None``, as a New one.

    ``answers`` are config fields written over the base, ``hardware`` the ``<engine>`` overrides, absent when the
    step was not answered. Everything that can refuse does so before the first write: the name, the source, an answer
    that is not a config field, an override outside its domain. A refusal changes nothing.
    """
    store = mgr.presetops.store
    hardware = hardware or {}
    name = store.save_name(name)
    engineconf.validate_overrides(hardware)
    source = None if source is None else canonical_name(source)
    edited = presetconf.apply_edits(await _base(mgr, source), answers)
    loaded = source is not None and store.active == source
    cost = cost_of(loaded=loaded, hardware_changed=not loaded and await _hardware_differs(mgr, hardware))
    if source is not None and source != name:
        name = await stationops.rename_station(mgr, source, name)
    store.save(name, edited, trigger="save")
    if hardware:
        stationhardware.write_everywhere(store, hardware)
    await _execute(mgr, cost, name, hardware)
    return StationSaved(name, restarted=cost is not Cost.STORE_ONLY)
