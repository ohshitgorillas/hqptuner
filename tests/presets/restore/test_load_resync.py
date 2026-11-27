"""A request that restarts hqplayerd resyncs HQPTuner's picture of the engine, and the waits that follow it.

``POST /restore`` RESTARTS hqplayerd, so once the daemon accepted one, every reading HQPTuner holds about the engine
(the ``State`` snapshot, the enumerations, the live memory of settings the engine cannot carry across a mode or chain
change) describes a process that no longer exists. The contract asserted here: the picture is gone the moment the
daemon accepts the request, a request it refused takes nothing down, an apply answers only once the engine it
restarted is Ready again, and a preset load that waited for that reads the settings archive no more than its own
restore needs.

The managers here hold only the 8088 client. The restart the daemon makes is played onto the phase as wire facts from
a table (``restart_wire``), so what a case reads is what the restart request itself did.
"""

import contextlib
from typing import Any

import httpx
from conftest import ManagerFactory
from narrow import FixtureError
from restart_wire import stand_ready, through_restarts
from virtual_clock import VirtualClock

from hqptuner.core.lifecycle import Outcome
from hqptuner.core.manager import ConnectionManager
from hqptuner.lanes import settle
from hqptuner.lanes.http.restore import RestoreOutcome
from hqptuner.presets import presetlane

#: A window the restart comes back inside: the engine is out of reach for five clock seconds.
RESTART_WINDOW = 15.0

#: The generation the picture below was read in, and the engine's ``filterNx`` it holds.
GENERATION = 0
PRE_RESTART_FILTER_NX = "1"

#: What `_filter_nx` answers when the picture holds no State at all, or a State with no ``filterNx``.
NO_STATE = "<no State>"
NO_FILTER_NX = "<no filterNx>"

#: The preset the load cases load.
STORED = "Stored"


def _filter_nx(manager: ConnectionManager) -> str:
    """The ``filterNx`` the manager's picture holds: ``NO_STATE`` or ``NO_FILTER_NX`` when it holds none."""
    state = manager.readings.state
    return NO_STATE if state is None else state.get("filterNx", NO_FILTER_NX)


async def _restart_over(manager: ConnectionManager) -> str:
    """Hold a picture of the engine, send the daemon a restart request, and read the picture afterwards.

    The request is a restore of the backup the daemon hands out. A request the daemon refuses raises on the wire, which
    is the case's own business and not read.
    """
    manager.readings.take_engine(GENERATION, state={"mode": "0", "filterNx": PRE_RESTART_FILTER_NX})
    http = manager.require_http()

    async def request() -> None:
        await http.restore(await http.backup(), "system")

    with contextlib.suppress(httpx.HTTPError):
        await settle.restart(manager, request)
    return _filter_nx(manager)


# --- the picture does not outlive a restart the daemon accepted ---------------
# A stale reading is worse than none: everything that folds the picture into a
# saved config would write settings off a process that is gone.


async def test_a_restart_request_the_daemon_accepted_takes_down_the_picture_held_before_it(
    http_manager_factory: ManagerFactory, http_daemon: dict[str, Any]
) -> None:
    assert await _restart_over(http_manager_factory(http_daemon)) == NO_STATE


async def test_a_restart_request_the_daemon_refused_takes_down_nothing(
    http_manager_factory: ManagerFactory, restore_refusing_http_daemon: dict[str, Any]
) -> None:
    assert await _restart_over(http_manager_factory(restore_refusing_http_daemon)) == PRE_RESTART_FILTER_NX


# --- a staged apply answers once the engine it restarted is Ready again -------


async def _outcome_when_a_staged_apply_answers(manager: ConnectionManager, clock: VirtualClock) -> Outcome:
    """How the restart the apply made stood when the apply answered, the engine coming back after five clock seconds."""
    when_answered: list[Outcome] = []

    async def apply() -> None:
        report = await manager.applyops.apply({}, {"title": "Renamed"})
        if report.persistent is None or report.persistent.outcome is not RestoreOutcome.APPLIED:
            raise FixtureError(reason=f"the apply never reached the persistent lane: {report.persistent}")
        when_answered.append(manager.phase.outcome())

    await through_restarts(manager, clock, apply(), restarts=1)
    return when_answered[0]


async def test_a_staged_apply_does_not_answer_before_the_engine_it_restarted_is_ready_again(
    http_manager_factory: ManagerFactory, http_daemon: dict[str, Any], clock: VirtualClock
) -> None:
    manager = http_manager_factory(http_daemon, alarm_threshold=RESTART_WINDOW)
    assert await _outcome_when_a_staged_apply_answers(manager, clock) is Outcome.LANDED


# --- what a preset load costs the 8088 lane ----------------------------------
# The restart a load triggers is followed by a whole connect body on the engine
# that came back, and that body already reads the settings archive. A load that
# waited for it re-reads nothing; one whose wait gave up reads it itself.


async def _archive_reads_by_a_load(
    manager: ConnectionManager, http_daemon: dict[str, Any], clock: VirtualClock, *, engine_comes_back: bool
) -> int:
    """How many times the daemon's settings archive was read while the stored preset loaded."""
    await presetlane.save(manager, STORED)
    already_read = int(http_daemon["_backup_reads"])

    async def load() -> None:
        await presetlane.load(manager, STORED)

    if engine_comes_back:
        await through_restarts(manager, clock, load(), restarts=1)
    else:
        stand_ready(manager, clock)
        await load()
    return int(http_daemon["_backup_reads"]) - already_read


async def test_a_preset_load_that_waited_for_the_engine_to_come_back_reads_the_settings_archive_once(
    http_manager_factory: ManagerFactory, http_daemon: dict[str, Any], clock: VirtualClock
) -> None:
    manager = http_manager_factory(http_daemon, alarm_threshold=RESTART_WINDOW)
    assert await _archive_reads_by_a_load(manager, http_daemon, clock, engine_comes_back=True) == 1


async def test_a_preset_load_whose_wait_for_the_engine_gave_up_reads_the_settings_archive_twice(
    http_manager_factory: ManagerFactory, http_daemon: dict[str, Any], clock: VirtualClock
) -> None:
    manager = http_manager_factory(http_daemon, alarm_threshold=RESTART_WINDOW)
    assert await _archive_reads_by_a_load(manager, http_daemon, clock, engine_comes_back=False) == 2
