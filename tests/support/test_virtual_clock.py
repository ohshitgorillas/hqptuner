"""HQPlayer falling silent while a reply is already being awaited, as the suite's clock meets it.

A request sent before the test silences HQPlayer is still waiting on its reply at that moment. The daemon answers
nothing more, so that reply never counts: the wait runs out on the clock at the deadline it began with, the way it
would against a real daemon, and anything waiting behind it, a shutdown's grace included, is free to elapse.

A task that holds the clock is working off it, on a thread or a socket the clock cannot see, so time stands still under
it however many other tasks wait on an outcome, and moves again when the hold is released or the task itself waits.
"""

import asyncio
from dataclasses import dataclass

import pytest
from virtual_clock import VirtualClock

#: The per-request deadline, in virtual seconds: the production request timeout.
REQUEST_TIMEOUT = 5.0
#: Virtual seconds that pass before the request goes out, so the wait does not begin at the clock's zero.
BEFORE_REQUEST = 2.0
#: Virtual seconds that pass between the request going out and HQPlayer falling silent.
SENT_BEFORE_SILENCE = 1.0
#: How long the test waits on the clock for the reply wait to end; far past any deadline it could run out at.
CEILING = 10 * REQUEST_TIMEOUT
#: What the daemon would have answered, had it still been answering.
LATE_ANSWER = "<GetInfo/>"
#: The deadline of the task waiting on an outcome beside a held one, in virtual seconds.
DEADLINE = 10.0
#: How long a held task waits on the clock itself, in virtual seconds.
WITHIN_HOLD = 5.0
#: The two things ``_idle_and_release_in_order`` records.
RELEASED = "released"
ANSWERED = "answered"
#: Event loop turns the test lets pass before it reads the clock; far more than any move of time takes.
TURNS = 20


@dataclass(frozen=True)
class Silenced:
    """How a reply wait under way when HQPlayer fell silent ended, and the clock readings either side of it."""

    awaiting: asyncio.Task[str]
    began: float
    ended: float


async def _silenced_mid_reply(clock: VirtualClock) -> Silenced:
    """Start a reply wait, let ``SENT_BEFORE_SILENCE`` pass, silence HQPlayer, then let the answer arrive.

    The test waits on the clock, never on the task, so the clock sees it waiting and can move to the reply's deadline.
    """
    sent = asyncio.Event()
    answered = asyncio.Event()
    finished = asyncio.Event()

    async def reply() -> str:
        sent.set()
        await answered.wait()
        return LATE_ANSWER

    async def request() -> str:
        answer: str = await clock.wait_for(reply(), REQUEST_TIMEOUT)
        return answer

    await clock.sleep(BEFORE_REQUEST)
    began = clock.monotonic()
    awaiting = asyncio.create_task(request())
    awaiting.add_done_callback(lambda _: finished.set())
    await sent.wait()
    await clock.sleep(SENT_BEFORE_SILENCE)
    clock.fall_silent()
    answered.set()
    await clock.wait(finished, CEILING)
    awaiting.cancel()
    await asyncio.wait({awaiting})
    return Silenced(awaiting, began, clock.monotonic())


async def test_a_reply_awaited_when_hqplayer_falls_silent_runs_out_instead_of_taking_a_late_answer() -> None:
    silenced = await _silenced_mid_reply(VirtualClock())
    with pytest.raises(TimeoutError):
        silenced.awaiting.result()


async def test_a_reply_awaited_when_hqplayer_falls_silent_runs_out_at_the_deadline_it_began_with() -> None:
    silenced = await _silenced_mid_reply(VirtualClock())
    assert silenced.ended - silenced.began == REQUEST_TIMEOUT


@dataclass(frozen=True)
class Held:
    """A task holding the clock while busy off it, and a task waiting on an outcome beside it.

    The holder stays alive past its release until ``leave``, so a release that did not take shows as a clock still held.
    """

    clock: VirtualClock
    finish: asyncio.Event
    leave: asyncio.Event
    holder: asyncio.Task[None]
    waiter: asyncio.Task[None]

    async def end(self) -> None:
        """Release the holder and let every task finish."""
        self.finish.set()
        self.leave.set()
        await asyncio.gather(self.holder, self.waiter)


async def _turns() -> None:
    """Let the event loop run ``TURNS`` turns, each of which runs whatever the last one scheduled."""
    for _ in range(TURNS):
        await asyncio.sleep(0)


async def _held_beside_a_waiter(clock: VirtualClock) -> Held:
    """Park a task on an outcome ``DEADLINE`` away, after another has taken a hold and gone busy off the clock."""
    busy = asyncio.Event()
    finish = asyncio.Event()
    leave = asyncio.Event()

    async def holder() -> None:
        try:
            with clock.hold():
                busy.set()
                await finish.wait()
            await leave.wait()
        finally:
            busy.set()

    async def wait_out() -> None:
        await clock.sleep(DEADLINE)

    held = asyncio.create_task(holder())
    await busy.wait()
    waiter = asyncio.create_task(wait_out())
    await _turns()
    return Held(clock, finish, leave, held, waiter)


async def _readings_while_held(clock: VirtualClock) -> tuple[float, float]:
    """The clock's reading before the waiter parked, and after the loop has run with a task holding it."""
    before = clock.monotonic()
    held = await _held_beside_a_waiter(clock)
    during = clock.monotonic()
    await held.end()
    return before, during


async def _reading_after_release(clock: VirtualClock) -> float:
    held = await _held_beside_a_waiter(clock)
    held.finish.set()
    await _turns()
    reading = clock.monotonic()
    await held.end()
    return reading


async def _reading_after_a_held_task_waits(clock: VirtualClock) -> float:
    async def request() -> None:
        with clock.hold():
            await clock.sleep(WITHIN_HOLD)

    request_task = asyncio.create_task(request())
    await _turns()
    reading = clock.monotonic()
    request_task.cancel()
    await asyncio.wait({request_task})
    return reading


async def _idle_and_release_in_order(clock: VirtualClock) -> list[str]:
    """What happened, in order, to a task awaiting ``idle`` and to the hold it waited out."""
    happened: list[str] = []

    async def idler() -> None:
        await clock.idle()
        happened.append(ANSWERED)

    held = await _held_beside_a_waiter(clock)
    idling = asyncio.create_task(idler())
    await _turns()
    happened.append(RELEASED)
    held.finish.set()
    await _turns()
    idling.cancel()
    await held.end()
    await asyncio.wait({idling})
    return happened


async def test_time_stands_still_while_a_held_task_is_busy_off_the_clock_beside_an_outcome_waiter() -> None:
    before, during = await _readings_while_held(VirtualClock())
    assert during == before


async def test_time_moves_to_the_deadline_once_the_held_task_is_released() -> None:
    assert await _reading_after_release(VirtualClock()) == DEADLINE


async def test_time_moves_to_the_deadline_of_a_held_task_that_waits_on_the_clock_itself() -> None:
    assert await _reading_after_a_held_task_waits(VirtualClock()) == WITHIN_HOLD


async def test_idle_answers_only_after_the_held_task_is_released() -> None:
    assert await _idle_and_release_in_order(VirtualClock()) == [RELEASED, ANSWERED]
