"""What the suite gate keeps per test, and what it says when it refuses a run.

``scripts/gates/testing/check_suite_time.py`` takes, beside the bar, a
``Measured(cpu, PerTest(record, probe))``; ``PerTest``'s ``probe`` is the report the idle probe wrote, whose
``cpu`` mapping holds each test's CPU in seconds, and ``record`` is where the
gate keeps the readings of the last run it passed, one file per branch. A run
that passes, the first one included, leaves its readings in ``record``; a run
the gate refuses leaves ``record`` as it was, so the next refusal is still
explained against the last green run.

``breakdown(record, now) -> Breakdown`` compares the readings of a refused run
with the record. Its ``together`` is whether more than half of the tests the
two hold in common rose: then the run is dear because of the host or a cost the
tests share, not because of one test.

These cases hand-build the report, the probe report and the record under
``tmp_path``. Nothing here runs pytest.
"""

import json
from pathlib import Path

import pytest
from gate_scripts import load_gate

GATE_PATH = Path(__file__).resolve().parents[3] / "scripts" / "gates" / "testing" / "check_suite_time.py"

GATE = load_gate(GATE_PATH, "check_suite_time_breakdown_under_test")

#: The CPU of the bar every case starts from, and a run 7.5 s over it, which the gate refuses.
BAR_SECONDS = 50.0
REFUSED_SECONDS = 57.5

#: A run within the band, which the gate passes.
PASSED_SECONDS = 52.0

#: What the last green run recorded for one test, and what a later run read for it.
THEN = 0.125
NOW = 0.25


def write_report(tmp_path: Path) -> Path:
    """Write a green junit report."""
    path = tmp_path / "junit.xml"
    path.write_text(
        '<?xml version="1.0" encoding="utf-8"?><testsuites name="pytest tests">'
        '<testsuite name="pytest" errors="0" failures="0" skipped="0" tests="1" time="12.000">'
        '<testcase classname="tests.test_probe" name="test_one" time="0.001" />'
        "</testsuite></testsuites>",
        encoding="utf-8",
    )
    return path


def write_bar(tmp_path: Path) -> Path:
    """Write the bar the cases judge against."""
    path = tmp_path / "suite-cpu.json"
    path.write_text(json.dumps({"seconds": BAR_SECONDS, "wall": 12.0}), encoding="utf-8")
    return path


def write_probe(tmp_path: Path, cpu: dict[str, float]) -> Path:
    """Write an idle-probe report holding ``cpu``."""
    path = tmp_path / "idle-probe.json"
    path.write_text(json.dumps({"exitstatus": 0, "tests": dict.fromkeys(cpu, 0.0), "cpu": cpu}), encoding="utf-8")
    return path


def written(path: Path) -> dict[str, float]:
    """Read the record back."""
    readings: dict[str, float] = json.loads(path.read_text(encoding="utf-8"))
    return readings


def readings(*, rose: int, steady: int, prefix: str) -> tuple[dict[str, float], dict[str, float]]:
    """Return the readings of ``rose`` tests that cost more now than then and ``steady`` that cost the same."""
    names = [f"{prefix}::{index}" for index in range(rose + steady)]
    then = dict.fromkeys(names, THEN)
    now = {name: NOW if index < rose else THEN for index, name in enumerate(names)}
    return then, now


def with_strangers(then: dict[str, float], now: dict[str, float]) -> tuple[dict[str, float], dict[str, float]]:
    """Return the readings with a test only ``then`` holds and one only ``now`` holds, the latter dearer than any."""
    return {**then, "t::gone": THEN}, {**now, "t::new": 4 * NOW}


@pytest.mark.parametrize(
    ("then", "now", "together"),
    [
        (*readings(rose=4, steady=0, prefix="t"), True),
        (*readings(rose=3, steady=1, prefix="t"), True),
        (*readings(rose=2, steady=2, prefix="t"), False),
        (*readings(rose=1, steady=3, prefix="t"), False),
        (*readings(rose=3, steady=2, prefix="t"), True),
        (*readings(rose=2, steady=3, prefix="t"), False),
        (*with_strangers(*readings(rose=2, steady=0, prefix="t")), True),
        (*with_strangers(*readings(rose=1, steady=1, prefix="t")), False),
    ],
    ids=[
        "all rose",
        "three of four",
        "two of four",
        "one of four",
        "three of five",
        "two of five",
        "two of two and a new test",
        "one of two and a new test and a gone one",
    ],
)
def test_most_tests_rose_together_only_when_more_than_half_of_those_in_both_rose(
    *, then: dict[str, float], now: dict[str, float], together: bool
) -> None:
    assert GATE.breakdown(then, now).together == together


@pytest.mark.parametrize("bar", [True, False], ids=["within the bar", "no bar yet"])
def test_a_run_that_passes_leaves_its_readings_as_the_record(tmp_path: Path, *, bar: bool) -> None:
    record = tmp_path / "suite-cpu-tests.json"
    probe = write_probe(tmp_path, {"t::a": NOW, "t::b": THEN})
    baseline = write_bar(tmp_path) if bar else tmp_path / "suite-cpu.json"
    GATE.check(write_report(tmp_path), baseline, GATE.Measured(PASSED_SECONDS, GATE.PerTest(record, probe)))
    assert written(record) == {"t::a": NOW, "t::b": THEN}


def test_a_run_the_gate_refuses_leaves_the_record_as_it_was(tmp_path: Path) -> None:
    record = tmp_path / "suite-cpu-tests.json"
    record.write_text(json.dumps({"t::a": THEN}), encoding="utf-8")
    probe = write_probe(tmp_path, {"t::a": NOW})
    GATE.check(write_report(tmp_path), write_bar(tmp_path), GATE.Measured(REFUSED_SECONDS, GATE.PerTest(record, probe)))
    assert written(record) == {"t::a": THEN}
