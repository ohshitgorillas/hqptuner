"""A dial whose ``GetInfo`` handshake the daemon answers ``result="Error"``.

An Error reply is an answer, complete and correctly paired, so the handshake has answered and a connection stands:
the daemon is Reachable on the socket the answer came on, and the dial is not a refused one.

The scene runs ``ConnectionManager.run`` on a virtual clock against the Control API fake with no configuration lane,
so Reachable is the only phase a standing connection can take, lets the clock run past the window, and keeps the phase
and the handshakes the daemon answered. Both cases read the one scene, driven once for the process.
"""

import asyncio
import functools
from pathlib import Path
from typing import NamedTuple

from apps import READY_CEILING, advanced, settled
from audit_scenes import Scenes
from fake_control import DEFAULTS, CommandLog, serve_shared
from fixtures_daemons import handshakes
from virtual_clock import VirtualClock

from hqptuner.config import Config
from hqptuner.core.lifecycle import Phase
from hqptuner.core.manager import ConnectionManager

#: The window a manager built on the default config runs under.
WINDOW = 15.0
#: Clock let run after the first dial: twice the window, long enough for a dial counted as refused to turn Alarm
#: and to be redialed on the retry cadence.
OBSERVED_SPAN = 2 * WINDOW

#: The daemon's own diagnostic on its refusal of the handshake, the element text of its Error reply.
DIAGNOSTIC = "handshake declined by the test daemon"


class Seen(NamedTuple):
    """What the scene kept: the phase the manager stands in and the handshakes the daemon answered."""

    phase: Phase
    handshakes: int


async def drive() -> Seen:
    """A manager whose every ``GetInfo`` the daemon answers ``result="Error"``, after the observed span."""
    clock = VirtualClock()
    commands: CommandLog = []
    state = {**DEFAULTS, "_error": "GetInfo", "_error_text": DIAGNOSTIC}
    server = await asyncio.start_server(functools.partial(serve_shared, state=state, log=commands), "127.0.0.1", 0)
    manager = ConnectionManager(
        Config(hqp_host="127.0.0.1", hqp_control_port=server.sockets[0].getsockname()[1]), clock=clock
    )
    task = clock.spawn(manager.run())
    try:
        await settled(clock)
        await advanced(clock, OBSERVED_SPAN)
        return Seen(manager.phase.standing.phase, handshakes(commands))
    finally:
        manager.stop()
        await asyncio.wait_for(task, READY_CEILING)
        await manager.aclose()
        server.close()
        await server.wait_closed()


def refused_handshake(scenes: Scenes) -> Seen:
    """The scene of a handshake answered ``result="Error"``, driven the first time it is asked for in the process."""
    return scenes.of((Path(__file__).name, "handshake_error"), Seen, lambda _root: asyncio.run(drive()))


def test_a_handshake_answered_with_an_error_stands_the_daemon_reachable(scenes: Scenes) -> None:
    assert refused_handshake(scenes).phase is Phase.REACHABLE


def test_a_handshake_answered_with_an_error_is_no_refused_dial_and_keeps_the_socket_it_came_on(scenes: Scenes) -> None:
    assert refused_handshake(scenes).handshakes == 1
