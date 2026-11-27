"""The gate that refuses a test suite that spends more CPU than its bar.

``scripts/gates/testing/check_suite_time.py`` reads the junit XML report pytest wrote
(``--junitxml``) for red or green, the CPU the run spent as the run stamp recorded
it, and a JSON bar, ``{"seconds": <cpu s>, "wall": <that run's wall s>}``, and
answers with an exit code. A green run within ``ESCALATE`` seconds of the bar
passes, and becomes the new bar only when it is cheaper, so a passing run never
raises it; one further over needs the owner's ``accept``, and an accepted run
becomes the new bar; one at or past ``REJECT`` over is refused with or without
it. A red report is not judged and not recorded, a stamp with no CPU figure
fails because nothing was measured, and a missing bar is seeded from the first
green run.

What is judged and recorded is the CPU, on every path that records: a cheaper
run, an accepted run and the first green run. The wall time in the report is no
part of the verdict, so a busy host does not move it.

These cases hand-build the report XML and the bar JSON under ``tmp_path`` and
call the script's checking function with those paths, the pattern of
``test_coverage_floor.py``. Observable contract is the int exit code, over one
call or a sequence of calls sharing a bar path. Nothing here runs pytest, and
nothing here reads the gate's internals.

A branch with no bar of its own is judged against ``parent``, the bar of the
recorded branch nearest it in history. A refused run leaves it with none; once
a run passes, the branch has its own, and the bar it passed against is still
not raised by it.

The seams are ``check(report, baseline, measured, *, accept=False, parent=None)
-> int``, ``measured.cpu`` being the figure the stamp holds;
``stamped_cpu(stamp) -> float | None``, that figure or None when the stamp
holds none; ``nearest(divergences) -> str | None``, which picks that branch from
each candidate's pair of commit counts as ``git rev-list --left-right --count
HEAD...<branch>`` gives them; ``recorded_bars(main) -> dict[str, Path]``, the
bar files beside the main checkout by branch, a ``/`` in a branch name written
``--`` in the file name; and ``prune(bars, live) -> list[str]``, which deletes
the bar of every branch not alive and names those branches, sorted.
"""

import json
from pathlib import Path

import pytest
from gate_scripts import load_gate

#: The gate script under test, found relative to this file rather than through
#: an import: it lives in ``scripts/gates/``, outside any package.
GATE_PATH = Path(__file__).resolve().parents[3] / "scripts" / "gates" / "testing" / "check_suite_time.py"


GATE = load_gate(GATE_PATH, "check_suite_time_under_test")
CHECK = GATE.check
MEASURED = GATE.Measured

#: The CPU of the last green run every bar-carrying case starts from.
BASELINE_SECONDS = 50.0

#: 3.0 s over ``BASELINE_SECONDS``: inside the escalate band, so it passes
#: against that bar and would raise it if a passing run were recorded as it ran.
WITHIN_SECONDS = 53.0

#: 7.5 s over ``BASELINE_SECONDS``: past the escalate band, short of the reject
#: band, so it fails without accept against that bar.
ESCALATED_SECONDS = 57.5

#: Where a branch with no bar of its own would keep one, beside its parent's.
OWN_BASELINE_NAME = "own-suite-cpu.json"

#: The wall time of the junit report in every case that does not vary it: far
#: from the CPU figures, so a verdict that followed it would show.
WALL_SECONDS = 12.0


def write_report(tmp_path: Path, seconds: float = WALL_SECONDS, *, failures: int = 0, errors: int = 0) -> Path:
    """Write a junit report shaped the way pytest's ``--junitxml`` writes one.

    ``time`` on the ``testsuite`` element is the session's elapsed wall time,
    three decimals; ``failures`` and ``errors`` are the counts a red run carries.
    """
    body = (
        '<?xml version="1.0" encoding="utf-8"?>'
        '<testsuites name="pytest tests">'
        f'<testsuite name="pytest" errors="{errors}" failures="{failures}" skipped="0" tests="3" '
        f'time="{seconds:.3f}" timestamp="2026-09-06T12:00:00.000000+00:00" hostname="probe">'
        '<testcase classname="tests.test_probe" name="test_one" time="0.001" />'
        "</testsuite></testsuites>"
    )
    path = tmp_path / "junit.xml"
    path.write_text(body, encoding="utf-8")
    return path


def write_baseline(tmp_path: Path, seconds: float) -> Path:
    """Write the bar file: JSON ``{"seconds": <cpu>, "wall": <wall>}``."""
    path = tmp_path / "suite-cpu.json"
    path.write_text(json.dumps({"seconds": seconds, "wall": WALL_SECONDS}), encoding="utf-8")
    return path


# --- 1. one green run against a 50.0 s bar, over the escalate and reject bands


@pytest.mark.parametrize(
    ("seconds", "accept", "expected"),
    [
        (53.0, False, 0),
        (55.0, False, 0),
        (57.5, False, 1),
        (57.5, True, 0),
        (59.9, True, 0),
        (60.0, True, 1),
        (61.0, False, 1),
    ],
)
def test_a_green_run_is_judged_by_seconds_over_the_baseline_with_accept_clearing_only_the_escalate_band(
    tmp_path: Path, *, seconds: float, accept: bool, expected: int
) -> None:
    report = write_report(tmp_path)
    baseline = write_baseline(tmp_path, BASELINE_SECONDS)
    assert CHECK(report, baseline, MEASURED(seconds), accept=accept) == expected


@pytest.mark.parametrize(("wall", "expected"), [(12.0, 0), (400.0, 0)])
def test_a_run_is_judged_on_its_cpu_whatever_its_wall_time_was(tmp_path: Path, *, wall: float, expected: int) -> None:
    baseline = write_baseline(tmp_path, BASELINE_SECONDS)
    assert CHECK(write_report(tmp_path, wall), baseline, MEASURED(WITHIN_SECONDS)) == expected


def test_a_run_whose_cpu_is_far_over_is_refused_though_its_wall_time_is_far_under(tmp_path: Path) -> None:
    baseline = write_baseline(tmp_path, BASELINE_SECONDS)
    assert CHECK(write_report(tmp_path, 5.0), baseline, MEASURED(ESCALATED_SECONDS)) == 1


def test_a_stamp_with_no_cpu_figure_fails_because_nothing_was_measured(tmp_path: Path) -> None:
    baseline = write_baseline(tmp_path, BASELINE_SECONDS)
    assert CHECK(write_report(tmp_path), baseline, MEASURED(None)) == 1


@pytest.mark.parametrize(
    ("stamp", "expected"),
    [({"start": 1.0, "cpu_wait": 0.5, "cpu": 46.25}, 46.25), ({"start": 1.0, "cpu_wait": 0.5}, None)],
    ids=["with a cpu figure", "without one"],
)
def test_the_stamp_yields_the_cpu_figure_it_holds_or_none(
    tmp_path: Path, stamp: dict[str, float], expected: float | None
) -> None:
    path = tmp_path / "stamp.json"
    path.write_text(json.dumps(stamp), encoding="utf-8")
    assert GATE.stamped_cpu(path) == expected


# --- 2. a refused run does not move the baseline --------------------------------


def test_a_refused_run_is_not_recorded_so_the_next_run_is_still_judged_against_the_old_baseline(
    tmp_path: Path,
) -> None:
    baseline = write_baseline(tmp_path, BASELINE_SECONDS)
    CHECK(write_report(tmp_path), baseline, MEASURED(57.5))
    second = CHECK(write_report(tmp_path), baseline, MEASURED(62.0))
    assert second == 1


# --- 3. a red run is neither judged nor recorded --------------------------------


def test_a_red_run_fails_without_being_judged_even_when_faster_than_the_baseline(
    tmp_path: Path,
) -> None:
    baseline = write_baseline(tmp_path, BASELINE_SECONDS)
    red = CHECK(write_report(tmp_path, failures=1), baseline, MEASURED(20.0))
    assert red == 1


# --- 4. a branch with no bar of its own is judged against its parent's bar -------


def test_a_run_refused_against_the_parent_bar_leaves_the_branch_without_a_bar_so_the_next_run_meets_it_again(
    tmp_path: Path,
) -> None:
    parent = write_baseline(tmp_path, BASELINE_SECONDS)
    own = tmp_path / OWN_BASELINE_NAME
    CHECK(write_report(tmp_path), own, MEASURED(ESCALATED_SECONDS), parent=parent)
    assert CHECK(write_report(tmp_path), own, MEASURED(ESCALATED_SECONDS), parent=parent) == 1


def test_a_run_passed_against_the_parent_bar_leaves_the_branch_that_bar_rather_than_its_own_slower_time(
    tmp_path: Path,
) -> None:
    parent = write_baseline(tmp_path, BASELINE_SECONDS)
    own = tmp_path / OWN_BASELINE_NAME
    CHECK(write_report(tmp_path), own, MEASURED(WITHIN_SECONDS), parent=parent)
    assert CHECK(write_report(tmp_path), own, MEASURED(ESCALATED_SECONDS), parent=parent) == 1


# --- 5. the nearest recorded branch, as git counts commits ------------------------


@pytest.mark.parametrize(
    ("divergences", "expected"),
    [
        ({"release": (1, 9), "trunk": (2, 0)}, "release"),
        ({"release": (3, 0), "trunk": (2, 9)}, "trunk"),
    ],
)
def test_the_nearest_branch_is_the_one_with_fewest_commits_on_head_not_on_it(
    *, divergences: dict[str, tuple[int, int]], expected: str
) -> None:
    assert GATE.nearest(divergences) == expected


@pytest.mark.parametrize(
    ("divergences", "expected"),
    [
        ({"release": (2, 4), "trunk": (2, 1)}, "trunk"),
        ({"release": (2, 0), "trunk": (2, 3)}, "release"),
    ],
)
def test_between_branches_tied_on_commits_on_head_the_nearest_has_fewest_commits_not_on_head(
    *, divergences: dict[str, tuple[int, int]], expected: str
) -> None:
    assert GATE.nearest(divergences) == expected


# --- 6. the bars recorded beside the main checkout, and pruning the dead ones -----


@pytest.mark.parametrize(
    ("branch", "file_name"),
    [("dev", ".suite-cpu.dev.json"), ("stream/hw-gate", ".suite-cpu.stream--hw-gate.json")],
)
def test_a_bar_file_beside_the_main_checkout_is_recorded_under_the_branch_it_names(
    tmp_path: Path, *, branch: str, file_name: str
) -> None:
    (tmp_path / file_name).write_text(json.dumps({"seconds": BASELINE_SECONDS, "wall": WALL_SECONDS}), encoding="utf-8")
    assert GATE.recorded_bars(tmp_path).get(branch) == tmp_path / file_name


def test_pruning_names_the_branches_not_alive_whose_bars_it_deleted_in_sorted_order(tmp_path: Path) -> None:
    bars = {branch: tmp_path / f".suite-cpu.{branch}.json" for branch in ("zeta", "alive", "alpha")}
    for path in bars.values():
        path.write_text(json.dumps({"seconds": BASELINE_SECONDS, "wall": WALL_SECONDS}), encoding="utf-8")
    assert GATE.prune(bars, {"alive"}) == ["alpha", "zeta"]
