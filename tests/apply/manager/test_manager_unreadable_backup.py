"""A daemon whose configuration lane answers ``/backup`` on connect with bytes that are no settings archive.

Reachable moves to Ready only once the configuration lane's read has
answered on this connection, and an unreadable archive is not that answer. The control connection stands meanwhile.
The scene runs ``ConnectionManager.run`` on a virtual clock against the Control API fake and an 8088 fake whose backup
archive is an error page, lets poll intervals pass, and keeps the phase and the handshakes the daemon received. Both
cases read the one scene, driven once for the process.
"""

import asyncio
import contextlib
import functools
from collections.abc import AsyncIterator
from pathlib import Path
from typing import NamedTuple

import fake_http
from apps import advanced, settled
from audit_scenes import Scenes
from fake_control import DEFAULTS, CommandLog, serve_shared
from fixtures_daemons import ManagerRig, handshakes
from virtual_clock import VirtualClock

from hqptuner.core.lifecycle import Phase

#: The manager's poll interval: every span below is counted in these.
POLL = 2.0
#: The window, long enough that no span below reaches it, so Alarm never stands in for Down.
WINDOW = 20 * POLL
#: Polls let pass after the connect before the manager is read: enough for any redial to have happened.
SPAN = 3 * POLL


class Seen(NamedTuple):
    """What the scene kept: the phase the manager stands in and the handshakes the daemon received."""

    phase: Phase
    handshakes: int


@contextlib.asynccontextmanager
async def control_fake(commands: CommandLog) -> AsyncIterator[int]:
    """A Control API fake with a State of its own, served on this loop and logging into ``commands``; its port."""
    handler = functools.partial(serve_shared, state={**DEFAULTS}, log=commands)
    server = await asyncio.start_server(handler, "127.0.0.1", 0)
    try:
        yield int(server.sockets[0].getsockname()[1])
    finally:
        server.close()
        await server.wait_closed()


async def drive(root: Path) -> Seen:
    """A manager holding an 8088 client on a fake whose backup archive is an error page, after the connect and the
    span."""
    clock = VirtualClock()
    rig = ManagerRig(clock, root)
    commands: CommandLog = []
    async with contextlib.AsyncExitStack() as stack:
        port = await stack.enter_async_context(control_fake(commands))
        stack.push_async_callback(rig.close)
        lane = rig.serve(fake_http.state(_corrupt_backup=True))
        manager = rig.start(port, lane, hqp_http_port=int(lane["_port"]), poll_interval=POLL, alarm_threshold=WINDOW)
        await settled(clock)
        await advanced(clock, SPAN)
        return Seen(manager.phase.standing.phase, handshakes(commands))


def unreadable_backup(scenes: Scenes) -> Seen:
    """The scene of a connect whose backup is unreadable, driven the first time it is asked for in the process."""
    return scenes.of((Path(__file__).name, "unreadable_backup"), Seen, lambda root: asyncio.run(drive(root)))


def test_an_unreadable_backup_on_connect_leaves_the_daemon_standing_reachable(scenes: Scenes) -> None:
    assert unreadable_backup(scenes).phase is Phase.REACHABLE


def test_an_unreadable_backup_on_connect_keeps_the_control_connection_it_arrived_on(scenes: Scenes) -> None:
    assert unreadable_backup(scenes).handshakes == 1
