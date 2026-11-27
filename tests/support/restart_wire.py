"""A daemon that restarts when asked, played as wire facts onto a manager that holds no control connection.

A manager that never connected cannot see the daemon go and come back, so the suites that only need a restart to end
play its wire facts onto the phase from a table, at the clock readings the table gives. A case spawns the work that
asks for the restart on the clock, and each restart the work makes is answered once it has asked: the dial the manager
took down is refused, then the new instance answers ``GetInfo`` and its form.
"""

import asyncio
from collections.abc import Coroutine
from typing import Any

from apps import READY_CEILING
from virtual_clock import VirtualClock

from hqptuner.core.lifecycle import Fact
from hqptuner.core.manager import ConnectionManager

#: The facts one restart puts on the wire after the request is accepted: at each clock reading, counted from when the
#: restart is played, the fact that reading brings.
RETURN: list[tuple[float, Fact]] = [
    (0.5, Fact.DIAL_REFUSED),
    (3.0, Fact.GETINFO_ANSWERED),
    (5.0, Fact.FORM_ANSWERED),
]


def stand_ready(mgr: ConnectionManager, clock: VirtualClock) -> None:
    """Stand Ready on the instance the first request goes to."""
    mgr.phase.report(Fact.GETINFO_ANSWERED, clock.monotonic())
    mgr.phase.report(Fact.FORM_ANSWERED, clock.monotonic())


async def play_return(mgr: ConnectionManager, clock: VirtualClock) -> None:
    """Report each fact of ``RETURN`` at its clock reading, counted from now.

    A reading is reached only once everything the clock knows of waits on it, so the facts come after the work that
    spawned the restart is parked on the wait for it, or has ended.
    """
    start = clock.monotonic()
    for at, fact in RETURN:
        await clock.advance(start + at - clock.monotonic())
        mgr.phase.report(fact, clock.monotonic())


async def through_restarts(
    mgr: ConnectionManager, clock: VirtualClock, work: Coroutine[Any, Any, None], restarts: int
) -> None:
    """Run ``work`` on the clock against a manager standing Ready, playing the return of each of its ``restarts``."""
    stand_ready(mgr, clock)
    task = clock.spawn(work)
    for _ in range(restarts):
        await play_return(mgr, clock)
    await asyncio.wait_for(task, READY_CEILING)
