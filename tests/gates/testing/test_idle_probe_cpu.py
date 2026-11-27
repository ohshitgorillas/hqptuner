"""The CPU the idle probe and the run stamp record.

``scripts/idle_probe.py`` records, beside each test's idle, the CPU the test
spent: ``cpu(start, end) -> float`` is the CPU time that passed between two
readings, and the report gains ``"cpu": {<node id>: <cpu s>}`` next to the
``tests`` it already holds. ``scripts/pytest_plugins/run_stamp.py`` records in
the run stamp, at session finish, ``"cpu"``: the CPU the session spent from its
start. Both are the one reading ``run_stamp.cpu_seconds`` takes, this process's
CPU time plus its reaped children's.

The first case hands in readings from a table; every reading is a sum of powers
of two, so the expected figure is exact in floating point. The others run a real
pytest process over a throwaway test that spends at least ``SPIN`` seconds of
CPU, and read the files it leaves: the CPU recorded for that test, and for the
session, is at least what the test spent. The session's figure must also
survive another session starting in the same process, as the gate suite's own
tests do, so the second case spends its CPU before one.
"""

import json
import os
from pathlib import Path

import idle_probe
import pytest

pytest_plugins = ["pytester"]

#: The reading at the start of the test and at its end: an eighth of a second of CPU passed.
START = idle_probe.Reading(wall=8.0, cpu=2.0, cpu_wait=1.0)
END = idle_probe.Reading(wall=8.5, cpu=2.125, cpu_wait=1.25)

#: The CPU time the throwaway test spends, at least.
SPIN = 0.05

SPINNING_TEST = f"""
import time


def test_spins():
    start = time.process_time()
    while time.process_time() - start < {SPIN}:
        pass
"""

#: A throwaway suite that spends ``SPIN`` seconds of CPU and then runs a session of its own in the same process.
NESTING_TEST = f"""
import time

pytest_plugins = ["pytester"]


def test_spins_then_runs_a_session(pytester):
    start = time.process_time()
    while time.process_time() - start < {SPIN}:
        pass
    pytester.makepyfile(test_inner="def test_one():\\n    pass\\n")
    pytester.runpytest_inprocess("-p", "run_stamp")
"""

#: Where the plugins live, so the throwaway session loads them by name.
PLUGIN_DIRS = [Path(idle_probe.__file__).parent, Path(idle_probe.__file__).parent / "pytest_plugins"]


def run_session(pytester: pytest.Pytester, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Run the throwaway suite with both plugins loaded and return its root directory."""
    monkeypatch.setenv("PYTHONPATH", os.pathsep.join(str(path) for path in PLUGIN_DIRS))
    pytester.makepyfile(test_spin=SPINNING_TEST)
    pytester.runpytest_subprocess("-p", "idle_probe", "-p", "run_stamp", "test_spin.py")
    return pytester.path


def test_the_cpu_a_test_spent_is_the_cpu_time_that_passed_between_its_readings() -> None:
    assert idle_probe.cpu(START, END) == 0.125


def test_the_report_holds_the_cpu_each_test_spent_beside_its_idle(
    pytester: pytest.Pytester, monkeypatch: pytest.MonkeyPatch
) -> None:
    report = json.loads((run_session(pytester, monkeypatch) / idle_probe.REPORT_NAME).read_text(encoding="utf-8"))
    assert report["cpu"]["test_spin.py::test_spins"] >= SPIN


def test_the_stamp_holds_the_cpu_the_session_spent_though_another_session_ran_in_the_process_after_it_started(
    pytester: pytest.Pytester, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("PYTHONPATH", os.pathsep.join(str(path) for path in PLUGIN_DIRS))
    pytester.makepyfile(test_outer=NESTING_TEST)
    pytester.runpytest_subprocess("-p", "run_stamp", "test_outer.py")
    stamp = json.loads((pytester.path / ".pytest-run.json").read_text(encoding="utf-8"))
    assert stamp.get("cpu", 0.0) >= SPIN
