"""The connect body and the heartbeat, as the daemon's standing sees them.

The loop dials, handshakes, fills the readings and
polls, and every move of the phase is the wire fact behind it. Each case runs ``loader.run`` on a virtual clock against
the Control API fake and the 8088 fake, moves one of them from the test's side of the wire, lets poll intervals pass,
and reads the phase, the generation or the readings that come back.

A restart and a foreign chain switch are each read by several cases, so each is a module-scoped fixture driven once on
managers of its own; a restart and a chain switch are no question of the 8088 lane, so the restart runs on a manager
with no management credentials. What a failing 8088 pass proves is decided by two pure functions, ``form_fact`` and
the standing's ``transition``, and the cases about it read those.
"""

import asyncio
import contextlib
import functools
from collections.abc import AsyncIterator, Awaitable, Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import fake_http
import pytest
from apps import READY_CEILING, advanced, settled
from fake_control import DEFAULTS, restart_into, serve_shared, take_lane_down
from narrow import present
from virtual_clock import VirtualClock

from hqptuner.conf.httpconf import HttpConfigClient
from hqptuner.config import Config
from hqptuner.core import loader
from hqptuner.core.lifecycle import CONNECTED_PHASES, Fact, Phase, Standing, transition
from hqptuner.core.manager import ConnectionManager
from hqptuner.core.readings import Source, Stamp
from hqptuner.lanes.http.forms import FormsOutcome

#: The manager's poll interval: every window below is counted in these.
POLL = 2.0
#: The window, three polls long, so a lane gone for good turns Alarm inside a handful of passes.
WINDOW = 3 * POLL
#: Passes a recovering daemon is given to come back; reached only when it never does.
RECOVERY_PASSES = 20
#: Passes let run with the control lane gone for good: well past the window.
GONE_PASSES = 6

#: The 8088 lane's behaviors, as the fake's state knobs: answering every page, answering every page 503, and
#: answering every page with the credential refusal.
ANSWERING = "answering"
UNAVAILABLE = "unavailable"
REFUSING = "refusing"
#: No listener at the 8088 port at all: every dial to it is refused.
UNLISTENED = "unlistened"
#: No management credentials: the manager holds no 8088 client, so there is no lane to answer or to fail.
ABSENT = "absent"
LANE_KNOBS: dict[str, dict[str, object]] = {
    ANSWERING: {},
    UNAVAILABLE: {"_down": True},
    REFUSING: {"_refuse_auth": True},
    UNLISTENED: {},
    ABSENT: {},
}

#: The output mode the fake restarts into, and the mode index its State reports for it afterwards.
RESTARTED_MODE = "sdm"
RESTARTED_MODE_INDEX = "2"
#: The dither and modulator enum IDs the restarted instance boots on.
RESTARTED_DITHER = "0"
RESTARTED_MODULATOR = "0"

#: The chain the engine runs before a foreign chain switch, and the one its State reports after it, each a
#: State field to its list index on the chain's own lists.
CHAIN_BEFORE = {"mode": "1", "filterNx": "2", "filter1x": "2", "shaper": "1"}
CHAIN_AFTER = {"mode": "2", "filterNx": "1", "filter1x": "1", "shaper": "0"}


@dataclass
class Rig:
    """A loop running against both fakes: its manager, the control fake's live State, and the 8088 fake's state."""

    manager: ConnectionManager
    engine: dict[str, str]
    lane: dict[str, Any]


Build = Callable[..., Awaitable[Rig]]


async def _closed(server: asyncio.Server) -> None:
    server.close()
    await server.wait_closed()


async def _stopped(stop: asyncio.Event, task: asyncio.Task[None], manager: ConnectionManager) -> None:
    stop.set()
    await asyncio.wait_for(task, READY_CEILING)
    await manager.aclose()


async def stand(
    stack: contextlib.AsyncExitStack,
    clock: VirtualClock,
    root: Path,
    lane: str,
    engine: dict[str, str],
    *,
    unlistened: int = 0,
) -> Rig:
    """Start ``loader.run`` on a manager over a Control API fake of its own, with ``engine`` as State overrides, and
    over the 8088 fake ``lane`` names, handed over once the loop idles on the clock. Everything is closed when ``stack``
    is, the manager first. ``unlistened`` is the port an ``UNLISTENED`` lane is dialed on."""
    state = {**DEFAULTS, **engine}
    control = await asyncio.start_server(functools.partial(serve_shared, state=state), "127.0.0.1", 0)
    stack.push_async_callback(_closed, control)
    http: HttpConfigClient | None = None
    http_state: dict[str, Any] = {}
    if lane != ABSENT:
        spawned = fake_http.spawn(fake_http.state(**LANE_KNOBS[lane]))
        stack.callback(next, spawned, None)
        http_state = next(spawned)
        http = HttpConfigClient("127.0.0.1", unlistened if lane == UNLISTENED else int(http_state["_port"]), "u", "p")
        stack.push_async_callback(http.aclose)
    cfg = Config(
        hqp_host="127.0.0.1",
        hqp_control_port=int(control.sockets[0].getsockname()[1]),
        poll_interval=POLL,
        alarm_threshold=WINDOW,
        backup_dir=root / "backups",
        preset_dir=root / "presets",
    )
    manager = ConnectionManager(cfg, http, clock=clock)
    stop = asyncio.Event()
    stack.push_async_callback(_stopped, stop, clock.spawn(loader.run(manager, stop)), manager)
    await settled(clock)
    return Rig(manager, state, http_state)


@pytest.fixture
async def rig(clock: VirtualClock, tmp_path: Path, closed_port: int) -> AsyncIterator[Build]:
    """Start ``loader.run`` on a manager over both fakes, handed over once the loop idles on the clock.

    ``lane`` is one of the 8088 behaviors above; keyword arguments are the control fake's State overrides.
    """
    async with contextlib.AsyncExitStack() as stack:

        async def build(lane: str = ANSWERING, **engine: str) -> Rig:
            return await stand(stack, clock, tmp_path, lane, engine, unlistened=closed_port)

        yield build


async def _passes_until(clock: VirtualClock, done: Callable[[], bool], limit: int) -> int:
    """Let poll intervals pass one at a time until ``done`` holds or ``limit`` have passed; the count that passed."""
    for passes in range(limit):
        if done():
            return passes
        await advanced(clock, POLL)
    return limit


def _connected_after_a_departure(manager: ConnectionManager) -> Callable[[], bool]:
    """Whether a connection stands again, made after at least one proven departure."""

    def done() -> bool:
        standing = manager.phase.standing
        return standing.phase in CONNECTED_PHASES and standing.generation > 0

    return done


async def _restarted(rig: Rig, clock: VirtualClock, window: int = 1) -> None:
    """Restart the control fake into another mode, turning ``window`` dials away, and let the loop dial back in."""
    rig.engine["_restart_window"] = str(window)
    restart_into(rig.engine, RESTARTED_MODE, RESTARTED_DITHER, RESTARTED_MODULATOR)
    await _passes_until(clock, _connected_after_a_departure(rig.manager), RECOVERY_PASSES)


@dataclass(frozen=True)
class Restarted:
    """What a manager reads once the control fake restarted into another mode and the loop dialed back in: the
    generation it stands at, the mode index in its State reading, and the stamp its Engine reading carries."""

    generation: int
    mode: str
    stamp: Stamp | None


async def drive_restart(root: Path, window: int) -> Restarted:
    """A manager with no credentials standing, then the daemon restarted with ``window`` dials turned away."""
    clock = VirtualClock()
    async with contextlib.AsyncExitStack() as stack:
        built = await stand(stack, clock, root, ABSENT, {})
        await _restarted(built, clock, window)
        manager = built.manager
        return Restarted(
            manager.phase.standing.generation, present(manager.readings.state)["mode"], manager.readings.engine_stamp
        )


async def drive_chain_switch(root: Path) -> dict[str, str]:
    """A manager standing Ready on the chain the engine runs, then the engine's own State moving to another chain with
    no command sent; the State reading two poll intervals later."""
    clock = VirtualClock()
    async with contextlib.AsyncExitStack() as stack:
        built = await stand(stack, clock, root, ANSWERING, CHAIN_BEFORE)
        built.engine.update(CHAIN_AFTER)
        await advanced(clock, 2 * POLL)
        return dict(present(built.manager.readings.state))


@pytest.fixture(scope="module", params=[1, 4], ids=["one_dial_turned_away", "four_dials_turned_away"])
def restarted(request: pytest.FixtureRequest, tmp_path_factory: pytest.TempPathFactory) -> Restarted:
    """The scene of a restart that turns ``window`` dials away, each driven once for the module."""
    return asyncio.run(drive_restart(tmp_path_factory.mktemp("restarted"), request.param))


@pytest.fixture(scope="module")
def chain_switched(tmp_path_factory: pytest.TempPathFactory) -> dict[str, str]:
    """The State reading after the foreign chain switch, driven once for the module."""
    return asyncio.run(drive_chain_switch(tmp_path_factory.mktemp("chain-switched")))


# --- Reachable and Ready: the handshake and the configuration lane's answer ---------------------------------------


@pytest.mark.parametrize(
    ("lane", "phase"),
    [
        (ANSWERING, Phase.READY),
        (UNAVAILABLE, Phase.REACHABLE),
        (UNLISTENED, Phase.REACHABLE),
        (REFUSING, Phase.REACHABLE),
    ],
    ids=["form_answered", "form_unavailable", "no_listener", "credentials_refused"],
)
async def test_the_daemon_is_ready_only_once_the_configuration_lane_answers_its_form(
    rig: Build, lane: str, phase: Phase
) -> None:
    built = await rig(lane)
    assert built.manager.phase.standing.phase is phase


def test_a_daemon_whose_configuration_lane_never_answers_stays_reachable_past_the_window() -> None:
    standing = transition(Standing(down_since=0.0), Fact.GETINFO_ANSWERED, 0.0, window=WINDOW)
    for passed in range(1, GONE_PASSES + 1):
        for fact in (present(loader.form_fact(FormsOutcome.NO_ANSWER)), Fact.WINDOW_RAN):
            standing = transition(standing, fact, passed * POLL, window=WINDOW)
    assert standing.phase is Phase.REACHABLE


async def test_a_configuration_lane_that_starts_answering_makes_the_daemon_ready_on_the_next_poll(
    rig: Build, clock: VirtualClock
) -> None:
    built = await rig(UNAVAILABLE)
    built.lane["_down"] = False
    await advanced(clock, POLL)
    assert built.manager.phase.standing.phase is Phase.READY


async def test_a_form_that_stops_answering_on_a_poll_drops_a_ready_daemon_to_reachable(
    rig: Build, clock: VirtualClock
) -> None:
    built = await rig(ANSWERING)
    built.lane["_down"] = True
    await advanced(clock, POLL)
    assert built.manager.phase.standing.phase is Phase.REACHABLE


def test_a_form_that_stops_answering_on_a_poll_leaves_the_generation_where_the_last_departure_put_it() -> None:
    # one departure first, so the generation the form failure must leave alone is one no fresh manager stands at
    ready = Standing(phase=Phase.READY, generation=1)
    stopped = transition(ready, present(loader.form_fact(FormsOutcome.NO_ANSWER)), POLL, window=WINDOW)
    assert stopped.generation == 1


# --- departures: the generation and the window ---------------------------------------------------------------------


def test_a_restart_advances_the_generation_once_however_many_dials_it_turns_away(restarted: Restarted) -> None:
    assert restarted.generation == 1


async def test_a_control_lane_gone_for_good_advances_the_generation_once_however_many_dials_are_refused(
    rig: Build, clock: VirtualClock
) -> None:
    built = await rig(ANSWERING)
    take_lane_down(built.engine)
    await _passes_until(clock, lambda: False, GONE_PASSES)
    assert built.manager.phase.standing.generation == 1


async def test_a_control_lane_gone_for_good_turns_alarm_once_the_window_has_run(
    rig: Build, clock: VirtualClock
) -> None:
    built = await rig(ANSWERING)
    take_lane_down(built.engine)
    await _passes_until(clock, lambda: False, GONE_PASSES)
    assert built.manager.phase.standing.phase is Phase.ALARM


# --- the readings belong to the connection they were read on --------------------------------------------------------


@pytest.mark.parametrize("restarted", [1], indirect=True, ids=["one_dial_turned_away"])
def test_the_readings_after_a_restart_are_the_restarted_instances(restarted: Restarted) -> None:
    assert restarted.mode == RESTARTED_MODE_INDEX


@pytest.mark.parametrize("restarted", [1], indirect=True, ids=["one_dial_turned_away"])
def test_the_readings_after_a_restart_are_stamped_with_the_generation_it_advanced_to(restarted: Restarted) -> None:
    assert restarted.stamp == Stamp(source=Source.ENGINE, generation=1)


@pytest.mark.parametrize("field", ["filterNx", "shaper"])
def test_a_foreign_chain_switch_leaves_the_engines_own_chain_in_the_readings(
    chain_switched: dict[str, str], field: str
) -> None:
    assert chain_switched[field] == CHAIN_AFTER[field]


# --- the credential verdict rides the readings ----------------------------------------------------------------------


@pytest.mark.parametrize(("lane", "verdict"), [(ANSWERING, True), (REFUSING, False)], ids=["accepted", "refused"])
async def test_credentials_ok_is_the_configuration_lanes_verdict_on_the_credentials(
    rig: Build, lane: str, *, verdict: bool
) -> None:
    built = await rig(lane)
    assert built.manager.readings.credentials_ok is verdict


async def test_a_credential_refusal_on_a_poll_leaves_a_ready_daemon_ready(rig: Build, clock: VirtualClock) -> None:
    built = await rig(ANSWERING)
    built.lane["_refuse_auth"] = True
    await advanced(clock, POLL)
    assert built.manager.phase.standing.phase is Phase.READY
