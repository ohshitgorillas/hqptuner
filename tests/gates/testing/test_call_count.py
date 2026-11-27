"""What the call-count plugin charges a test.

``scripts/pytest_plugins/call_count.py`` is a pytest plugin loaded with ``-p
call_count``. Between the start and the end of each phase of a test (setup,
call, teardown) it counts the Python functions the interpreter starts, in every
thread, and charges them to the test's node id. ``Counter.phase(node, *,
begins)`` is that window as a generator: the code run between its first
``next`` and its second is counted, and ``begins`` opens a new run of the test.
``Counter.passes()`` is what a session reports: one mapping of node id to count
per time the test ran, in order.

The window cases drive ``phase`` by hand around a function that calls a helper
a known number of times, so each count is compared by the exact difference two
bodies make; the bookkeeping in the window is the same for both and drops out.
One case runs the plugin in a real pytest process, over a throwaway file given
to pytest twice, and reads the report it writes.
"""

import contextlib
import json
import threading
from collections.abc import Callable, Iterator
from pathlib import Path

import call_count
import pytest

pytest_plugins = ["pytester"]

#: How many times the busy bodies call their helper.
CALLS = 1000


def helper() -> None:
    """Do nothing, so a call to it is the only thing it costs."""


def idle() -> None:
    return None


def busy() -> None:
    for _ in range(CALLS):
        helper()


def busy_on_another_thread() -> None:
    worker = threading.Thread(target=busy)
    worker.start()
    worker.join()


def idle_on_another_thread() -> None:
    worker = threading.Thread(target=idle)
    worker.start()
    worker.join()


@pytest.fixture
def counter() -> Iterator[call_count.Counter]:
    started = call_count.Counter()
    yield started
    started.stop()


def drive(counter: call_count.Counter, node: str, body: Callable[[], None], *, begins: bool = True) -> None:
    """Run ``body`` inside one counted phase of ``node``."""
    phase = counter.phase(node, begins=begins)
    next(phase)
    body()
    with contextlib.suppress(StopIteration):
        next(phase)


def test_a_body_that_calls_a_function_many_times_counts_exactly_those_calls_more(
    counter: call_count.Counter,
) -> None:
    drive(counter, "busy", busy)
    drive(counter, "idle", idle)
    last = counter.passes()[-1]
    assert last["busy"] - last["idle"] == CALLS


def test_a_function_started_on_another_thread_is_counted(counter: call_count.Counter) -> None:
    drive(counter, "busy", busy_on_another_thread)
    drive(counter, "idle", idle_on_another_thread)
    last = counter.passes()[-1]
    assert last["busy"] - last["idle"] == CALLS


def test_the_phases_of_one_run_add_up_to_one_count(counter: call_count.Counter) -> None:
    for begins in (True, False, False):
        drive(counter, "busy", busy, begins=begins)
        drive(counter, "idle", idle, begins=begins)
    last = counter.passes()[-1]
    assert last["busy"] - last["idle"] == 3 * CALLS


def test_a_test_that_runs_twice_is_reported_twice(counter: call_count.Counter) -> None:
    drive(counter, "busy", busy)
    drive(counter, "busy", busy)
    assert [sorted(one) for one in counter.passes()] == [["busy"], ["busy"]]


def test_a_test_that_runs_twice_is_charged_each_run_alone(counter: call_count.Counter) -> None:
    drive(counter, "busy", busy)
    drive(counter, "busy", idle)
    first, second = counter.passes()
    assert first["busy"] - second["busy"] == CALLS


def test_the_report_of_a_real_session_holds_every_pass_and_its_exit_status(
    pytester: pytest.Pytester, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("PYTHONPATH", str(Path(call_count.__file__).parent))
    pytester.makepyfile(test_probe="def test_one():\n    pass\n")
    report = tmp_path / "calls.json"
    pytester.runpytest_subprocess(
        "-p",
        "call_count",
        f"--call-count-report={report}",
        "--keep-duplicates",
        "test_probe.py",
        "test_probe.py",
    )
    written = json.loads(report.read_text(encoding="utf-8"))
    assert {"exitstatus": written["exitstatus"], "passes": [sorted(one) for one in written["passes"]]} == {
        "exitstatus": 0,
        "passes": [["test_probe.py::test_one"]] * 2,
    }
