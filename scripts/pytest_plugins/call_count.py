#!/usr/bin/env python3
"""Pytest plugin: count the Python functions each test starts, in every thread.

The reading is work done, not time taken: the interpreter reports each Python
function it starts (``sys.monitoring``, ``PY_START``), in any thread, and the
count between the start and the end of a phase of a test is charged to that
test. A test's setup, call and teardown each open one window, and the three add
up to one run of the test. The counting is switched on at the first line of the
window and off at the last, so this module's own bookkeeping is never counted.

At session finish the report is written to the path ``--call-count-report``
names: ``{"exitstatus": <int>, "passes": [{<node id>: <count>}, ...]}``, one
mapping per time the test ran in the session, in order. A file given to pytest
twice with ``--keep-duplicates`` runs every test twice, and the second mapping
holds the reading with the one-time setup already paid. Without the
option the plugin does nothing.

Loaded by ``-p call_count`` with ``scripts/pytest_plugins`` on ``PYTHONPATH``.
"""

from __future__ import annotations

import itertools
import json
import sys
from pathlib import Path
from typing import TYPE_CHECKING

import pytest

if TYPE_CHECKING:
    from collections.abc import Generator
    from types import CodeType

#: pytest finds the hooks below by name, never by reference; naming them here is
#: what tells a static dead-code sweep they are live.
__all__ = [
    "pytest_addoption",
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
        before = next(self._ticks)
        monitoring.set_events(self._tool, monitoring.events.PY_START)
        try:
            yield
        finally:
            monitoring.set_events(self._tool, 0)
            after = next(self._ticks)
            self._add(node, after - before - 1, begins=begins)

    def _add(self, node: str, calls: int, *, begins: bool) -> None:
        runs = self._runs.setdefault(node, [])
        if begins or not runs:
            runs.append(0)
        runs[-1] += calls

    def passes(self) -> list[dict[str, int]]:
        """Return one mapping of node id to count per time a test ran, in order."""
        width = max((len(runs) for runs in self._runs.values()), default=0)
        return [{node: runs[run] for node, runs in self._runs.items() if len(runs) > run} for run in range(width)]


#: The session's counter; empty when the option was not given.
_ACTIVE: list[Counter] = []


def _phase(item: pytest.Item, *, begins: bool) -> Generator[None, None, None]:
    """Count the wrapped hook for ``item``, or step aside when the plugin is off."""
    if not _ACTIVE:
        return (yield)
    return (yield from _ACTIVE[0].phase(item.nodeid, begins=begins))


def pytest_addoption(parser: pytest.Parser) -> None:
    """Add the option that names the report."""
    parser.getgroup("call_count").addoption(OPTION, default=None, help="write each test's function-call count here")


def pytest_sessionstart(session: pytest.Session) -> None:
    """Start counting when the report is asked for."""
    if session.config.getoption("call_count_report"):
        _ACTIVE[:] = [Counter()]


@pytest.hookimpl(wrapper=True)
def pytest_runtest_setup(item: pytest.Item) -> Generator[None, None, None]:
    """Open a new run of the test and count its setup."""
    return (yield from _phase(item, begins=True))


@pytest.hookimpl(wrapper=True)
def pytest_runtest_call(item: pytest.Item) -> Generator[None, None, None]:
    """Count the test's call."""
    return (yield from _phase(item, begins=False))


@pytest.hookimpl(wrapper=True)
def pytest_runtest_teardown(item: pytest.Item) -> Generator[None, None, None]:
    """Count the test's teardown."""
    return (yield from _phase(item, begins=False))


def pytest_sessionfinish(session: pytest.Session, exitstatus: int) -> None:
    """Write the report and give the tool id back."""
    if not _ACTIVE:
        return
    counter = _ACTIVE.pop()
    counter.stop()
    report = {"exitstatus": int(exitstatus), "passes": counter.passes()}
    Path(session.config.getoption("call_count_report")).write_text(json.dumps(report) + "\n", encoding="utf-8")
