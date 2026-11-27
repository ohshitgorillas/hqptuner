"""A manager whose dial is refused idles between dials as a background loop does.

The wait between two dials while Down is the connect loop's own idling, waited on by nobody. On a virtual clock it
therefore moves no time by itself: a manager left alone on a port nothing listens on dials once and then sits still
until the clock is advanced, where a wait on an outcome would dial again and again for as long as the loop turns.
"""

import asyncio

from apps import advanced, settled
from virtual_clock import VirtualClock

from hqptuner.config import Config
from hqptuner.core.manager import ConnectionManager

#: Event-loop turns given to a manager left alone: many times what one refused dial on loopback takes.
TURNS = 200


async def test_a_manager_whose_dial_is_refused_moves_no_time_until_the_clock_is_advanced(
    closed_port: int, clock: VirtualClock
) -> None:
    manager = ConnectionManager(Config(hqp_host="127.0.0.1", hqp_control_port=closed_port), clock=clock)
    running = clock.spawn(manager.run())
    await settled(clock)
    refused = clock.monotonic()
    for _ in range(TURNS):
        await asyncio.sleep(0)
    left_alone = clock.monotonic()
    await advanced(clock, manager.cfg.poll_interval)
    moved = clock.monotonic()
    manager.stop()
    await running
    await manager.aclose()

    assert (left_alone - refused, moved - refused) == (0.0, manager.cfg.poll_interval)
