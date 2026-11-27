"""Answers and faults that are no departure.

A ``result="Error"`` reply is a complete, correctly paired answer, so a connect or heartbeat read that gets one keeps
the control connection: no Down, no departure, no redial. A fault on the configuration lane while the control socket
stands is not a departure either: a Ready daemon steps back to Reachable on the control connection it already holds.
A frame on the control socket that will not parse makes HQPTuner close that socket itself: a taken Down at the
generation it stood at, which the dial that follows moves on from.

Each scene runs ``ConnectionManager.run`` on a virtual clock against the Control API fake and the 8088 fake, the 8088
client riding a transport that, once armed, raises one transport fault on every request, lets poll intervals pass, and
keeps the phase, the generation or the handshakes the daemon answered. Two cases read each scene, so a scene is a
module-scoped fixture driven once and both read what it kept.
"""

import asyncio
import contextlib
import functools
from collections.abc import AsyncIterator, Callable
from dataclasses import dataclass
from pathlib import Path
from typing import NamedTuple

import fake_http
import httpx
import pytest
from apps import advanced, settled
from fake_control import DEFAULTS, CommandLog, serve_shared
from fixtures_daemons import FaultingTransport, ManagerRig, handshakes
from narrow import FixtureError
from virtual_clock import VirtualClock

from hqptuner.core.lifecycle import Phase
from hqptuner.core.manager import ConnectionManager

#: The manager's poll interval.
POLL = 2.0
#: The window, long enough that nothing the cases do turns Alarm.
WINDOW = 20 * POLL
#: Poll intervals let pass after the error or the fault, enough for a dropped connection to be redialed.
OBSERVED_SPAN = 4 * POLL

#: Every read the Control API answers except the ``GetInfo`` handshake, each refused with ``result="Error"`` once the
#: daemon is told to: whatever a connect or a heartbeat reads, it gets the refusal.
REFUSED_READS = " ".join(
    [
        "State",
        "Status",
        "GetLicense",
        "GetModes",
        "GetFilters",
        "GetShapers",
        "GetRates",
        "GetJunkFilters",
        "VolumeRange",
        "MatrixListProfiles",
        "MatrixGetProfile",
        "ConfigurationGet",
    ]
)

#: The heartbeat read the daemon answers once with a whole frame that is not XML.
UNPARSED_READ = "Status"

#: The phases in which a control connection stands.
STANDING = frozenset({Phase.REACHABLE, Phase.READY})

#: Transport faults on the configuration lane: refused, timed out, reset, and a reply that will not parse.
LANE_FAULTS = [httpx.ConnectError, httpx.ReadTimeout, httpx.ReadError, httpx.RemoteProtocolError]
LANE_FAULT_IDS = ["refused", "timed_out", "reset", "unparseable"]


@dataclass
class Running:
    """A running manager, the control fake's live State and received commands, and the 8088 wire under it."""

    manager: ConnectionManager
    engine: dict[str, str]
    commands: CommandLog
    wire: FaultingTransport


class Seen(NamedTuple):
    """What a scene kept once the observed span had passed: the phase and generation the manager stands at, the
    generation it stood at before the fault, and the handshakes the daemon answered."""

    phase: Phase
    generation: int
    before: int
    handshakes: int


@contextlib.asynccontextmanager
async def stands(clock: VirtualClock, root: Path, **engine_overrides: str) -> AsyncIterator[Running]:
    """A manager running over both fakes, the 8088 fake answering its form, handed over once it idles on the clock;
    keyword arguments are the control fake's State overrides. Everything is closed on exit."""
    commands: CommandLog = []
    engine = {**DEFAULTS, **engine_overrides}
    server = await asyncio.start_server(functools.partial(serve_shared, log=commands, state=engine), "127.0.0.1", 0)
    rig = ManagerRig(clock, root)
    try:
        wire = FaultingTransport()
        lane = rig.serve(fake_http.state())
        manager = rig.start(
            int(server.sockets[0].getsockname()[1]), lane, wire=wire, poll_interval=POLL, alarm_threshold=WINDOW
        )
        await settled(clock)
        yield Running(manager, engine, commands, wire)
    finally:
        await rig.close()
        server.close()
        await server.wait_closed()


#: What a scene does to the running manager's fakes once it stands, before the observed span passes.
Act = Callable[[Running], None]


def refuse_every_read(running: Running) -> None:
    running.engine["_error"] = REFUSED_READS


def answer_status_with_a_frame_that_is_not_xml(running: Running) -> None:
    running.engine["_not_xml"] = UNPARSED_READ


def fault_the_lane(fault: type[httpx.TransportError]) -> Act:
    def arm(running: Running) -> None:
        running.wire.fault = lambda request: fault(request.url.path, request=request)

    return arm


def seen(act: Act, root: Path, *, refusing_from_the_start: bool = False, **engine_overrides: str) -> Seen:
    """A manager that stands Ready (not so where ``refusing_from_the_start``, the daemon refusing every read from the
    first connect), then ``act``, then the observed span."""

    async def drive() -> Seen:
        clock = VirtualClock()
        async with stands(clock, root, **engine_overrides) as running:
            standing = running.manager.phase.standing
            if not refusing_from_the_start and standing.phase is not Phase.READY:
                raise FixtureError(reason=f"the manager stands {standing.phase}, not Ready")
            before = standing.generation
            act(running)
            await advanced(clock, OBSERVED_SPAN)
            after = running.manager.phase.standing
            return Seen(after.phase, after.generation, before, handshakes(running.commands))

    return asyncio.run(drive())


@pytest.fixture(scope="module")
def refused_at_connect(tmp_path_factory: pytest.TempPathFactory) -> Seen:
    """The scene of a daemon refusing every read from the first connect, driven once for the module."""
    root = tmp_path_factory.mktemp("refused-at-connect")
    return seen(lambda _running: None, root, refusing_from_the_start=True, _error=REFUSED_READS)


@pytest.fixture(scope="module")
def refused_at_heartbeat(tmp_path_factory: pytest.TempPathFactory) -> Seen:
    """The scene of a daemon refusing every read from a heartbeat on a connection that already stood Ready, driven
    once for the module."""
    return seen(refuse_every_read, tmp_path_factory.mktemp("refused-at-heartbeat"))


@pytest.fixture(scope="module")
def unparsed_heartbeat(tmp_path_factory: pytest.TempPathFactory) -> Seen:
    """The scene of a Ready manager whose ``Status`` heartbeat read is answered once with a frame that is not XML,
    driven once for the module."""
    return seen(answer_status_with_a_frame_that_is_not_xml, tmp_path_factory.mktemp("not-xml"))


@pytest.fixture(scope="module", params=LANE_FAULTS, ids=LANE_FAULT_IDS)
def faulted_lane(request: pytest.FixtureRequest, tmp_path_factory: pytest.TempPathFactory) -> Seen:
    """The scene of a Ready manager whose configuration lane raises each fault on every request, each driven once for
    the module."""
    return seen(fault_the_lane(request.param), tmp_path_factory.mktemp("faulted-lane"))


# --- an Error reply on the control socket ---------------------------------------------------------------------------


def test_an_error_reply_to_a_connect_read_leaves_the_control_connection_standing(refused_at_connect: Seen) -> None:
    assert refused_at_connect.phase in STANDING


def test_an_error_reply_to_a_heartbeat_read_leaves_a_ready_daemon_ready(refused_at_heartbeat: Seen) -> None:
    assert refused_at_heartbeat.phase is Phase.READY


def test_an_error_reply_to_a_connect_read_keeps_the_control_socket_it_came_on(refused_at_connect: Seen) -> None:
    assert refused_at_connect.handshakes == 1


def test_an_error_reply_to_a_heartbeat_read_keeps_the_control_socket_it_came_on(refused_at_heartbeat: Seen) -> None:
    assert refused_at_heartbeat.handshakes == 1


# --- a frame that will not parse on the control socket --------------------------------------------------------------


def test_a_heartbeat_frame_that_is_not_xml_is_no_departure_and_leaves_the_generation_unchanged(
    unparsed_heartbeat: Seen,
) -> None:
    assert unparsed_heartbeat.generation == unparsed_heartbeat.before


def test_a_heartbeat_frame_that_is_not_xml_closes_the_control_socket_and_the_next_dial_handshakes_anew(
    unparsed_heartbeat: Seen,
) -> None:
    assert unparsed_heartbeat.handshakes == 2


# --- a fault on the configuration lane ------------------------------------------------------------------------------


def test_a_configuration_lane_fault_on_a_poll_steps_a_ready_daemon_back_to_reachable(faulted_lane: Seen) -> None:
    assert faulted_lane.phase is Phase.REACHABLE


def test_a_configuration_lane_fault_on_a_poll_keeps_the_control_socket(faulted_lane: Seen) -> None:
    assert faulted_lane.handshakes == 1
