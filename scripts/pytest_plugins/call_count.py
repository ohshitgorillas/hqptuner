#!/usr/bin/env python3
"""Pytest plugin: count the Python functions each test starts, in every thread.

The reading is work done, not time taken: the interpreter reports each Python
function it starts (``sys.monitoring``, ``PY_START``), in any thread, and the
count between the start and the end of a phase of a test is charged to that
test. A test's setup, call and teardown each open one window, and the three add
up to one run of the test. The counting is switched on at the first line of the
window and off at the last, so this module's own bookkeeping is never counted.

A fixture of any scope wider than one test is not the work of the test it
happens to be built in. Its build and its teardown each open a window of their
own inside the test's: what they count is taken off that test and kept against
the fixture, and the report names the tests that ask for it, so whoever reads
the report can charge each its share. A fixture no collected test asks for by
name, one reached only through ``request.getfixturevalue``, is charged to the
test it was last built in.

At session finish the report is written to the path ``--call-count-report``
names: ``{"exitstatus": <int>, "passes": [{<node id>: <count>}, ...], "shared":
[{"fixture": <name>, "calls": <count>, "tests": [<node id>, ...]}, ...]}``, one
mapping per time the test ran in the session, in order. A file given to pytest
twice with ``--keep-duplicates`` runs every test twice, and the second mapping
holds the reading with what the process does once, an import or a cache the
code under test keeps, already paid. Between the two passes every shared
fixture still standing is torn down, so the second pass builds each again and
the count kept against it is that build's. Without the option the plugin does
nothing.

Loaded by ``-p call_count`` with ``scripts/pytest_plugins`` on ``PYTHONPATH``.
"""

from __future__ import annotations

import functools
import itertools
import json
import sys
from pathlib import Path
from typing import TYPE_CHECKING, NamedTuple

import pytest

if TYPE_CHECKING:
    from collections.abc import Callable, Generator, Iterable
    from types import CodeType

    from _pytest.fixtures import SubRequest

#: pytest finds the hooks below by name, never by reference; naming them here is
#: what tells a static dead-code sweep they are live.
__all__ = [
    "pytest_addoption",
    "pytest_collection_finish",
    "pytest_fixture_setup",
    "pytest_runtest_call",
    "pytest_runtest_setup",
    "pytest_runtest_teardown",
    "pytest_sessionfinish",
    "pytest_sessionstart",
]

#: The option that switches the plugin on, and names where the report goes.
OPTION = "--call-count-report"

#: The tool ids ``sys.monitoring`` leaves to a profiler, last first, so the
#: debugger and coverage ids stay free.
TOOLS = (5, 4, 3, 2, 0)


class NoFreeToolError(RuntimeError):
    """Every ``sys.monitoring`` tool id this plugin may take is already in use."""

    def __init__(self) -> None:
        """Say that no tool id is free."""
        super().__init__("no sys.monitoring tool id is free for the call count")


class Counter:
    """The count of function starts per test run, filled by windows between ``next`` calls of ``phase``."""

    def __init__(self) -> None:
        """Claim a free tool id and register the callback that counts, with no event switched on yet."""
        monitoring = sys.monitoring
        free = [tool for tool in TOOLS if monitoring.get_tool(tool) is None]
        if not free:
            raise NoFreeToolError
        self._tool = free[0]
        self._runs: dict[str, list[int]] = {}
        self._shared: dict[str, int] = {}
        #: One entry per shared window open now, holding what the shared windows inside it counted.
        self._inside: list[int] = []
        #: What the outermost shared windows counted since the open phase began.
        self._taken = 0
        #: How many times ``_ticks`` was read for a mark, each read taking a number no function start got.
        self._marks = 0
        self._ticks = itertools.count()
        ticks = self._ticks

        def tick(_code: CodeType, _offset: int) -> None:
            next(ticks)

        monitoring.use_tool_id(self._tool, "call_count")
        monitoring.register_callback(self._tool, monitoring.events.PY_START, tick)

    def stop(self) -> None:
        """Unregister the callback and release the tool id, so nothing fires at interpreter shutdown."""
        monitoring = sys.monitoring
        monitoring.set_events(self._tool, 0)
        monitoring.register_callback(self._tool, monitoring.events.PY_START, None)
        monitoring.free_tool_id(self._tool)

    def phase(self, node: str, *, begins: bool) -> Generator[None, None, None]:
        """Count the function starts between this generator's first ``next`` and its second, against ``node``.

        ``begins`` opens a new run of the test; without it the count adds to
        the run the test is in. The generator is a hook wrapper's inner half,
        so the first line after ``yield`` runs the moment the wrapped hook is
        done and the counting stops there.
        """
        monitoring = sys.monitoring
        self._marks += 1
        before = next(self._ticks) - self._marks
        self._taken = 0
        monitoring.set_events(self._tool, monitoring.events.PY_START)
        try:
            yield
        finally:
            monitoring.set_events(self._tool, 0)
            self._marks += 1
            after = next(self._ticks) - self._marks
            self._add(node, after - before - self._taken, begins=begins)

    def shared(self, key: str, *, builds: bool) -> Generator[None, None, None]:
        """Count the function starts between this generator's first ``next`` and its second against ``key``.

        The window is opened inside a test's phase, and what it counts is taken
        off that test. ``builds`` replaces what ``key`` held, a fixture built
        again; without it the count adds, the fixture's teardown. A shared
        window opened inside this one is charged to its own key and not to this.
        """
        self._marks += 1
        before = next(self._ticks) - self._marks
        self._inside.append(0)
        try:
            yield
        finally:
            self._marks += 1
            whole = next(self._ticks) - self._marks - before
            own = whole - self._inside.pop()
            if self._inside:
                self._inside[-1] += whole
            else:
                self._taken += whole
            self._shared[key] = own if builds else self._shared.get(key, 0) + own

    def shared_costs(self) -> dict[str, int]:
        """Return what each shared key was charged: its last build and every teardown since."""
        return dict(self._shared)

    def runs(self, node: str) -> int:
        """Return how many runs of ``node`` have been opened."""
        return len(self._runs.get(node, ()))

    def _add(self, node: str, calls: int, *, begins: bool) -> None:
        runs = self._runs.setdefault(node, [])
        if begins or not runs:
            runs.append(0)
        runs[-1] += calls

    def passes(self) -> list[dict[str, int]]:
        """Return one mapping of node id to count per time a test ran, in order."""
        width = max((len(runs) for runs in self._runs.values()), default=0)
        return [{node: runs[run] for node, runs in self._runs.items() if len(runs) > run} for run in range(width)]


class Build(NamedTuple):
    """One shared fixture as last built: its name, where it is defined, which parameter, in which test, its undoing."""

    fixture: str
    baseid: str
    param: int
    node: str
    finish: Callable[[], None]


class Teardown:
    """The two ends of a shared fixture's teardown, registered either side of everything its build registers."""

    def __init__(self, counter: Counter, key: str) -> None:
        """Hold the counter and the key the teardown is charged to."""
        self._counter = counter
        self._key = key
        self._span: Generator[None, None, None] | None = None

    def begin(self) -> None:
        """Open the teardown's window; registered last, so it runs first."""
        self._span = self._counter.shared(self._key, builds=False)
        next(self._span)

    def end(self) -> None:
        """Close the window ``begin`` opened; registered first, so it runs last, and is idle after a failed build."""
        if self._span is not None:
            next(self._span, None)
            self._span = None


class Sharing:
    """The shared fixtures of one session: what each cost, and which tests ask for it."""

    def __init__(self) -> None:
        """Start the counter with no fixture built and no test collected."""
        self.counter = Counter()
        self._builds: dict[str, Build] = {}
        self._asks: dict[str, set[tuple[str, int]]] = {}
        self._node = ""

    def collected(self, items: Iterable[pytest.Item]) -> None:
        """Note, per test, the name and parameter of every fixture it asks for, directly or through another."""
        for item in items:
            if isinstance(item, pytest.Function):
                callspec = getattr(item, "callspec", None)
                chosen: dict[str, int] = {} if callspec is None else callspec.indices
                self._asks[item.nodeid] = {(name, chosen.get(name, 0)) for name in item.fixturenames}

    def phase(self, item: pytest.Item, *, begins: bool) -> Generator[None, None, None]:
        """Count one phase of ``item``, remembering it as the test any fixture is being built in."""
        self._node = item.nodeid
        return (yield from self.counter.phase(item.nodeid, begins=begins))

    def build(self, fixturedef: pytest.FixtureDef[object], request: SubRequest) -> Generator[None, object, object]:
        """Count one build of a shared fixture against it, and arrange for its teardown to be counted too."""
        key = f"{fixturedef.baseid}::{fixturedef.argname}[{request.param_index}]"
        teardown = Teardown(self.counter, key)
        fixturedef.addfinalizer(teardown.end)
        span = self.counter.shared(key, builds=True)
        next(span)
        try:
            result = yield
        finally:
            next(span, None)
        fixturedef.addfinalizer(teardown.begin)
        finish = functools.partial(fixturedef.finish, request)
        self._builds[key] = Build(fixturedef.argname, fixturedef.baseid, request.param_index, self._node, finish)
        return result

    def unbuild(self) -> None:
        """Tear down every shared fixture still standing, last built first, so the next test that asks builds it."""
        for build in reversed(list(self._builds.values())):
            build.finish()

    def _key_asked(self, node: str, fixture: str, param: int) -> str | None:
        """Return the key of the build ``node`` gets for ``fixture``: the one defined nearest the test."""
        found = [
            (len(build.baseid), key)
            for key, build in self._builds.items()
            if (build.fixture, build.param) == (fixture, param) and node.startswith(build.baseid)
        ]
        return max(found)[1] if found else None

    def shared(self) -> list[dict[str, object]]:
        """Return each shared fixture built, with what it was charged and the tests that ask for it."""
        askers: dict[str, list[str]] = {key: [] for key in self._builds}
        for node, asks in self._asks.items():
            for fixture, param in asks:
                key = self._key_asked(node, fixture, param)
                if key is not None:
                    askers[key].append(node)
        costs = self.counter.shared_costs()
        return [
            {"fixture": build.fixture, "calls": costs.get(key, 0), "tests": sorted(askers[key]) or [build.node]}
            for key, build in self._builds.items()
        ]


#: The session's shared fixtures and counter; empty when the option was not given.
_ACTIVE: list[Sharing] = []


def _phase(item: pytest.Item, *, begins: bool) -> Generator[None, None, None]:
    """Count the wrapped hook for ``item``, or step aside when the plugin is off."""
    if not _ACTIVE:
        return (yield)
    return (yield from _ACTIVE[0].phase(item, begins=begins))


def pytest_addoption(parser: pytest.Parser) -> None:
    """Add the option that names the report."""
    parser.getgroup("call_count").addoption(OPTION, default=None, help="write each test's function-call count here")


def pytest_sessionstart(session: pytest.Session) -> None:
    """Start counting when the report is asked for."""
    if session.config.getoption("call_count_report"):
        _ACTIVE[:] = [Sharing()]


def pytest_collection_finish(session: pytest.Session) -> None:
    """Note which fixtures each collected test asks for."""
    if _ACTIVE:
        _ACTIVE[0].collected(session.items)


@pytest.hookimpl(wrapper=True)
def pytest_fixture_setup(fixturedef: pytest.FixtureDef[object], request: SubRequest) -> Generator[None, object, object]:
    """Count the build of a fixture of any scope wider than one test against the fixture."""
    if not _ACTIVE or fixturedef.scope == "function":
        return (yield)
    return (yield from _ACTIVE[0].build(fixturedef, request))


@pytest.hookimpl(wrapper=True)
def pytest_runtest_setup(item: pytest.Item) -> Generator[None, None, None]:
    """Open a new run of the test and count its setup."""
    return (yield from _phase(item, begins=True))


@pytest.hookimpl(wrapper=True)
def pytest_runtest_call(item: pytest.Item) -> Generator[None, None, None]:
    """Count the test's call."""
    return (yield from _phase(item, begins=False))


def _last_of_its_pass(sharing: Sharing, item: pytest.Item, nextitem: pytest.Item | None) -> bool:
    """Return whether the test after ``item`` has already run as often as ``item`` has: a new pass starts there."""
    return nextitem is not None and sharing.counter.runs(nextitem.nodeid) >= sharing.counter.runs(item.nodeid)


def _teardown(sharing: Sharing, item: pytest.Item, nextitem: pytest.Item | None) -> Generator[None, None, None]:
    """Run the wrapped teardown, then at the end of a pass tear down every shared fixture still standing."""
    result = yield
    if _last_of_its_pass(sharing, item, nextitem):
        sharing.unbuild()
    return result


@pytest.hookimpl(wrapper=True)
def pytest_runtest_teardown(item: pytest.Item, nextitem: pytest.Item | None) -> Generator[None, None, None]:
    """Count the test's teardown, and with it the teardown of the shared fixtures a pass leaves standing."""
    if not _ACTIVE:
        return (yield)
    sharing = _ACTIVE[0]
    window = sharing.phase(item, begins=False)
    next(window)
    try:
        return (yield from _teardown(sharing, item, nextitem))
    finally:
        next(window, None)


def pytest_sessionfinish(session: pytest.Session, exitstatus: int) -> None:
    """Write the report and give the tool id back."""
    if not _ACTIVE:
        return
    sharing = _ACTIVE.pop()
    sharing.counter.stop()
    report = {"exitstatus": int(exitstatus), "passes": sharing.counter.passes(), "shared": sharing.shared()}
    Path(session.config.getoption("call_count_report")).write_text(json.dumps(report) + "\n", encoding="utf-8")
