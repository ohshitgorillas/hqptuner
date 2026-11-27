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
The real-session cases run the plugin in a real pytest process, over a throwaway
file given to pytest twice, and read the report it writes.

A fixture of any scope wider than one test is not the work of the test it
happens to be built in. ``Counter.shared(key, *, builds)`` is the window of one
build of it, or with ``builds`` false of its teardown, opened inside a test's
phase: what it counts is taken off the test and kept against ``key``, a build
replacing what the key held and a teardown adding to it, and a shared window
inside another is charged to its own key alone. ``Counter.shared_costs()`` is
the mapping of key to count. A real session reports each such fixture under
``shared`` with its count and the tests that ask for it, and builds every one
of them again for the second pass, so the pass that is read holds its cost.
"""

import contextlib
import functools
import json
import threading
from collections.abc import Callable, Iterator
from pathlib import Path

import call_count
import pytest
from narrow import FixtureError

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


def drive_shared(counter: call_count.Counter, key: str, body: Callable[[], None], *, builds: bool = True) -> None:
    """Run ``body`` inside one shared window of ``key``."""
    span = counter.shared(key, builds=builds)
    next(span)
    body()
    with contextlib.suppress(StopIteration):
        next(span)


def sharing(
    counter: call_count.Counter, key: str, body: Callable[[], None], *, builds: bool = True
) -> Callable[[], None]:
    """Return a test body that runs ``body`` itself and then again inside one shared window of ``key``."""

    def run() -> None:
        body()
        drive_shared(counter, key, body, builds=builds)

    return run


def nesting(counter: call_count.Counter, key: str, body: Callable[[], None]) -> Callable[[], None]:
    """Return a test body that builds ``key``, the build running ``body`` and then a build of ``key`` + " inner"."""

    def build() -> None:
        body()
        drive_shared(counter, f"{key} inner", body)

    def run() -> None:
        body()
        drive_shared(counter, key, build)

    return run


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


Body = Callable[[], None]


def both(counter: call_count.Counter, body_of: Callable[[call_count.Counter, str, Body], Body]) -> None:
    """Run the tests ``busy`` and ``idle``, each over the key of its name plus " fixture", as ``body_of`` shapes it."""
    for node, body in (("busy", busy), ("idle", idle)):
        drive(counter, node, body_of(counter, f"{node} fixture", body))


def spread_of_tests(counter: call_count.Counter) -> int:
    """Return how many more calls the test ``busy`` was last charged than the test ``idle``."""
    last = counter.passes()[-1]
    return last["busy"] - last["idle"]


def fixture_spread(counter: call_count.Counter) -> int:
    """Return how many more calls the key ``busy fixture`` is charged than ``idle fixture``."""
    costs = counter.shared_costs()
    return costs["busy fixture"] - costs["idle fixture"]


def test_work_inside_a_shared_window_is_not_charged_to_the_test_it_ran_in(counter: call_count.Counter) -> None:
    both(counter, sharing)
    assert spread_of_tests(counter) == CALLS


def test_work_inside_a_shared_window_is_charged_to_its_key(counter: call_count.Counter) -> None:
    both(counter, sharing)
    assert fixture_spread(counter) == CALLS


def test_a_fixture_built_again_is_charged_its_last_build_alone(counter: call_count.Counter) -> None:
    both(counter, sharing)
    both(counter, sharing)
    assert fixture_spread(counter) == CALLS


def test_the_teardown_of_a_shared_fixture_adds_to_what_its_build_cost(counter: call_count.Counter) -> None:
    both(counter, sharing)
    both(counter, functools.partial(sharing, builds=False))
    assert fixture_spread(counter) == 2 * CALLS


def test_a_shared_window_inside_another_is_not_charged_to_the_outer_key(counter: call_count.Counter) -> None:
    both(counter, nesting)
    assert fixture_spread(counter) == CALLS


def test_a_shared_window_inside_another_is_taken_off_the_test_once(counter: call_count.Counter) -> None:
    both(counter, nesting)
    assert spread_of_tests(counter) == CALLS


#: A throwaway conftest: a session fixture that writes a line each time it is built.
PROBE_CONFTEST = """
import pytest

@pytest.fixture(scope="session")
def built_once():
    with open({builds!r}, "a") as out:
        out.write("built\\n")
"""

#: A throwaway test file: two module fixtures that differ by ``CALLS`` calls on the way in and again on the way
#: out, and tests that ask for some of them and for the conftest's session fixture.
PROBE = """
import pytest

def helper():
    pass

def work(times):
    for _ in range(times):
        helper()

@pytest.fixture(scope="module")
def busy_thing():
    work({calls})
    yield
    work({calls})

@pytest.fixture(scope="module")
def idle_thing():
    work(0)
    yield
    work(0)

def test_one(busy_thing, built_once):
    pass

def test_two(busy_thing, idle_thing):
    pass

def test_three():
    pass
"""


#: The shared fixtures the probe defines; a plugin installed beside pytest may add its own to a report.
PROBE_FIXTURES = frozenset({"busy_thing", "idle_thing", "built_once"})


def report_of_the_probe(
    pytester: pytest.Pytester, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> dict[str, object]:
    """Run ``PROBE`` twice in one real pytest process under the plugin and return the report it wrote."""
    monkeypatch.setenv("PYTHONPATH", str(Path(call_count.__file__).parent))
    pytester.makeconftest(PROBE_CONFTEST.format(builds=str(tmp_path / "builds")))
    pytester.makepyfile(test_probe=PROBE.format(calls=CALLS))
    report = tmp_path / "calls.json"
    pytester.runpytest_subprocess(
        "-p",
        "call_count",
        f"--call-count-report={report}",
        "--keep-duplicates",
        "test_probe.py",
        "test_probe.py",
    )
    written: dict[str, object] = json.loads(report.read_text(encoding="utf-8"))
    return written


def shared_of(written: dict[str, object]) -> dict[str, dict[str, object]]:
    """Return the shared fixtures a report holds, by fixture name."""
    shared = written.get("shared", [])
    if not isinstance(shared, list):
        raise FixtureError(reason=f"the report's shared entry is {type(shared).__name__}, not a list")
    return {one["fixture"]: one for one in shared}


def calls_of(shared: dict[str, dict[str, object]], fixture: str) -> int:
    """Return what the report charges ``fixture``, zero when it does not hold it."""
    calls = shared.get(fixture, {}).get("calls", 0)
    if not isinstance(calls, int):
        raise FixtureError(reason=f"{fixture} is charged {calls!r}, not a count")
    return calls


def test_a_real_session_names_each_shared_fixture_with_the_tests_that_ask_for_it(
    pytester: pytest.Pytester, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    shared = shared_of(report_of_the_probe(pytester, tmp_path, monkeypatch))
    assert {fixture: one["tests"] for fixture, one in shared.items() if fixture in PROBE_FIXTURES} == {
        "busy_thing": ["test_probe.py::test_one", "test_probe.py::test_two"],
        "idle_thing": ["test_probe.py::test_two"],
        "built_once": ["test_probe.py::test_one"],
    }


def test_a_real_session_charges_a_shared_fixture_its_build_and_its_teardown(
    pytester: pytest.Pytester, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    shared = shared_of(report_of_the_probe(pytester, tmp_path, monkeypatch))
    assert calls_of(shared, "busy_thing") - calls_of(shared, "idle_thing") == 2 * CALLS


def test_a_real_session_builds_a_session_fixture_again_for_the_second_pass(
    pytester: pytest.Pytester, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    report_of_the_probe(pytester, tmp_path, monkeypatch)
    assert (tmp_path / "builds").read_text(encoding="utf-8").splitlines() == ["built", "built"]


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
