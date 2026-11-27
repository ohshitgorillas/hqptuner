"""The control connection coming down, by a fault in the connect loop or by HQPTuner's own hand.

A fault that escapes the connect-and-heartbeat loop while a connection stands ends that connection by HQPTuner's own
hand, which is no departure: the phase reads Down at the generation it stood at, and the Engine readings taken on that
connection are gone. HQPTuner taking the connection down itself leaves the manager holding no Engine readings
either.

Each scene runs ``ConnectionManager.run`` on a virtual clock against the Control API fake and the 8088 fake, the 8088
client riding a transport that raises one fault the loop does not handle on the first request after it is armed, and
keeps the phase, the generation and the readings. A reading lost to the fault is read beside a manager on the same
clock whose poll met none. Every scene is read by several cases, so it is driven once for the process.
"""

import asyncio
import contextlib
import functools
from collections.abc import AsyncIterator
from dataclasses import dataclass
from pathlib import Path
from typing import NamedTuple

import fake_http
import httpx
import pytest
from apps import advanced, settled
from audit_scenes import Scenes
from fake_control import DEFAULTS, serve_shared
from fixtures_daemons import FaultingTransport, ManagerRig
from narrow import FixtureError, present
from virtual_clock import VirtualClock

from hqptuner.core.lifecycle import Phase
from hqptuner.core.manager import ConnectionManager
from hqptuner.core.readings import Source, Stamp

#: The manager's poll interval: the fault fires on the first poll after it is armed.
POLL = 2.0
#: The window, long enough that a Down entered on a poll is still Down, not Alarm, when the case reads it.
WINDOW = 10 * POLL

#: The 8088 fake's knobs for a lane answering its form, so the connection stands Ready, and for one answering 503, so
#: it stands Reachable.
LANE_KNOBS: dict[Phase, dict[str, object]] = {Phase.READY: {}, Phase.REACHABLE: {"_down": True}}

#: The generation a fresh manager stands at, with no departure proven.
NO_DEPARTURE = 0

#: Why HQPTuner takes the control connection down in the cases that do.
TAKEN_DOWN_FOR = "a restart was requested"

#: The stamp an Engine reading taken on the fresh manager's connection carries.
READ_ON_THE_CONNECTION = Stamp(source=Source.ENGINE, generation=NO_DEPARTURE)


class _UnhandledFaultError(Exception):
    """A fault no handler inside the connect loop names, so it ends the loop and reaches ``run``."""


def _unhandled_fault(request: httpx.Request) -> Exception:
    return _UnhandledFaultError(request.url.path)


@dataclass
class Standing:
    """A running manager standing on one control connection, and the 8088 wire that can hand it the fault."""

    manager: ConnectionManager
    wire: FaultingTransport


class Faulted(NamedTuple):
    """A manager that stood in one phase and met a fault on its next poll: where it stands, the stamp of the Engine
    reading it holds, and the stamp of the Engine reading a calm manager on the same clock holds, where one ran."""

    phase: Phase
    generation: int
    reading: Stamp | None
    calm: Stamp | None


class TakenDown(NamedTuple):
    """A Ready manager before and just after HQPTuner took its control connection down, and once it had redialed:
    the stamp of its Engine reading, then whether it holds a control client and in which phase."""

    reading_before: Stamp | None
    reading_after: Stamp | None
    standing_before: tuple[Phase, bool]
    standing_after: tuple[Phase, bool]
    redialed: tuple[bool, Phase]


def _engine_reading(manager: ConnectionManager) -> Stamp | None:
    """The stamp of the Engine reading the manager holds, or None where it holds none."""
    snapshot = manager.readings.engine_snapshot()
    return None if snapshot is None else snapshot.stamp


def _standing(manager: ConnectionManager) -> tuple[Phase, bool]:
    """The phase the manager stands in, and whether it holds a control client."""
    return (manager.phase.standing.phase, manager.control is not None)


@contextlib.asynccontextmanager
async def control_fake() -> AsyncIterator[int]:
    """A Control API fake with a State of its own, served on this loop; its port."""
    server = await asyncio.start_server(functools.partial(serve_shared, state={**DEFAULTS}), "127.0.0.1", 0)
    try:
        yield int(server.sockets[0].getsockname()[1])
    finally:
        server.close()
        await server.wait_closed()


async def stand(clock: VirtualClock, rig: ManagerRig, port: int, phase: Phase) -> Standing:
    """Spawn ``run`` on a manager over the fake at ``port`` and an 8088 fake, handed over once it stands in the given
    phase with a control client and an Engine reading; a manager that does not is a broken fixture and raises."""
    wire = FaultingTransport(once=True)
    lane = rig.serve(fake_http.state(**LANE_KNOBS[phase]))
    manager = rig.start(port, lane, wire=wire, poll_interval=POLL, alarm_threshold=WINDOW)
    await settled(clock)
    if manager.phase.standing.phase is not phase:
        raise FixtureError(reason=f"the manager stands {manager.phase.standing.phase}, not {phase}")
    present(manager.control)
    present(manager.readings.engine_snapshot())
    return Standing(manager, wire)


async def drive_faulted(root: Path, phase: Phase) -> Faulted:
    """A manager standing in ``phase`` whose next poll met a fault the connect loop does not handle, beside a calm
    one on the same clock where ``phase`` is Ready."""
    clock = VirtualClock()
    rig = ManagerRig(clock, root)
    async with contextlib.AsyncExitStack() as stack:
        port = await stack.enter_async_context(control_fake())
        calm_port = await stack.enter_async_context(control_fake())
        stack.push_async_callback(rig.close)
        calm = await stand(clock, rig, calm_port, Phase.READY) if phase is Phase.READY else None
        faulted = await stand(clock, rig, port, phase)
        faulted.wire.fault = _unhandled_fault
        await advanced(clock, POLL)
        manager = faulted.manager
        return Faulted(
            manager.phase.standing.phase,
            manager.phase.standing.generation,
            _engine_reading(manager),
            None if calm is None else _engine_reading(calm.manager),
        )


async def drive_taken_down(root: Path) -> TakenDown:
    """A Ready manager whose control connection HQPTuner takes down."""
    clock = VirtualClock()
    rig = ManagerRig(clock, root)
    async with contextlib.AsyncExitStack() as stack:
        port = await stack.enter_async_context(control_fake())
        stack.push_async_callback(rig.close)
        manager = (await stand(clock, rig, port, Phase.READY)).manager
        reading_before, standing_before = _engine_reading(manager), _standing(manager)
        await manager.take_control_down(TAKEN_DOWN_FOR)
        reading_after, standing_after = _engine_reading(manager), _standing(manager)
        await settled(clock)
        return TakenDown(
            reading_before,
            reading_after,
            standing_before,
            standing_after,
            (manager.control is not None, manager.phase.standing.phase),
        )


def faulted(scenes: Scenes, phase: Phase) -> Faulted:
    """The scene of a manager standing in ``phase`` that met a fault on its next poll, driven once for the process."""
    return scenes.of(
        (Path(__file__).name, "faulted", phase), Faulted, lambda root: asyncio.run(drive_faulted(root, phase))
    )


def taken_down(scenes: Scenes) -> TakenDown:
    """The scene of HQPTuner taking a Ready manager's control connection down, driven once for the process."""
    return scenes.of((Path(__file__).name, "taken_down"), TakenDown, lambda root: asyncio.run(drive_taken_down(root)))


# --- a fault that ends the connect loop -----------------------------------------------------------------------------


@pytest.mark.parametrize("before", [Phase.READY, Phase.REACHABLE], ids=["from_ready", "from_reachable"])
def test_a_fault_that_ends_the_connect_loop_puts_the_phase_down(scenes: Scenes, before: Phase) -> None:
    assert faulted(scenes, before).phase is Phase.DOWN


@pytest.mark.parametrize("before", [Phase.READY, Phase.REACHABLE], ids=["from_ready", "from_reachable"])
def test_a_fault_that_ends_the_connect_loop_is_no_departure_and_leaves_the_generation_unchanged(
    scenes: Scenes, before: Phase
) -> None:
    assert faulted(scenes, before).generation == NO_DEPARTURE


def test_a_fault_that_ends_the_connect_loop_leaves_no_engine_reading_from_the_connection_it_ended(
    scenes: Scenes,
) -> None:
    observed = faulted(scenes, Phase.READY)
    assert (observed.calm, observed.reading) == (READ_ON_THE_CONNECTION, None)


# --- HQPTuner taking the control connection down --------------------------------------------------------------------


def test_taking_the_control_connection_down_leaves_no_engine_reading_from_the_connection_it_ended(
    scenes: Scenes,
) -> None:
    observed = taken_down(scenes)
    assert (observed.reading_before, observed.reading_after) == (READ_ON_THE_CONNECTION, None)


def test_taking_the_control_connection_down_leaves_the_phase_down_and_no_control_client(scenes: Scenes) -> None:
    observed = taken_down(scenes)
    assert (observed.standing_before, observed.standing_after) == ((Phase.READY, True), (Phase.DOWN, False))


def test_taking_the_control_connection_down_is_followed_at_once_by_a_redial(scenes: Scenes) -> None:
    assert taken_down(scenes).redialed == (True, Phase.READY)
