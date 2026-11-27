"""Gate: the offline suite spends no more CPU than its bar, within a few seconds.

Reads the CPU the run spent, as ``scripts/pytest_plugins/run_stamp.py`` stamps
it at session finish (this process's CPU time plus its reaped children's, from
session start), and compares it with the bar, kept in a gitignored file beside
the main checkout. CPU is work done, so host load does not move it. A run within
``ESCALATE`` seconds over the bar passes and leaves it where it is; a passing
run cheaper than the bar lowers it to that run's CPU, so the bar never creeps
up. A run past that needs the owner: ``--accept`` records it as the bar. A run
``REJECT`` seconds or more over the bar is refused with or without ``--accept``;
the way past is a cheaper suite.

A bar is ``{"seconds": <cpu s>, "wall": <that run's wall s>}``. The wall time is
no part of the verdict: ``scripts/pytest_plugins/suite_deadline.py`` reads it to
abort a hung run on the wall clock.

The junit report ``make test`` writes is read for red or green. A red report is
not judged and not recorded: a failing test often waits out a deadline instead
of returning on an event, and an aborted run looks cheap, so its CPU says
nothing either way. A missing report fails, as the coverage floor's does, and so
does a stamp with no CPU figure, since nothing was measured. A missing bar is
seeded from the run, so a fresh checkout is not red on its first run.

Each branch keeps its own bar, beside the main checkout's ``.coverage.json``
whichever tree runs the gate: a worktree resolves the main checkout through
git's common dir and the branch from its own ``HEAD``, so a green run on one
branch never judges or moves another branch's bar. A branch with no bar yet is
judged against the bar of the recorded branch nearest it in history, the one
with the fewest commits on ``HEAD`` not on it, ties going to the fewest commits
on it not on ``HEAD``; a pass records the cheaper of the run's CPU and that bar
as the branch's own. With no recorded branch to start from, the first green run
seeds the bar. Each run first deletes the bars of branches git no longer lists.
CI has no bar and seeds on every run.

Beside the bar the gate keeps each test's CPU from the last run it passed, per
branch, read from the ``cpu`` mapping of the idle probe's report. A refusal
prints, after its verdict, where the CPU went against that record: the tests
the record does not hold, the tests that rose most, the total of the tests both
hold then and now, how many rose and the median of now over then; and when more
than half of those rose it says so, since then the cause is the host or a cost
the tests share and not one test. Without a record or a probe report a refusal
prints its verdict alone.

Usage: ``python scripts/gates/testing/check_suite_time.py [--accept]``
"""

from __future__ import annotations

import json
import re
import runpy
import shutil
import statistics
import subprocess
import sys
from pathlib import Path
from typing import TYPE_CHECKING, NamedTuple

if TYPE_CHECKING:
    from collections.abc import Callable, Mapping

ROOT = Path(__file__).resolve().parent.parent.parent.parent

#: CPU seconds over the bar past which the run needs the owner's accept.
ESCALATE = 5.0
#: CPU seconds over the bar at or past which no accept is taken.
REJECT = 10.0

#: How many tests each list of a refusal's breakdown names.
LISTED = 10

#: Where the `test` target and the `pytest-offline` hook write their report.
REPORT_NAME = ".pytest-junit.xml"
#: The stamp ``scripts/pytest_plugins/run_stamp.py`` writes, holding the run's CPU.
STAMP_NAME = ".pytest-run.json"
#: The report ``scripts/idle_probe.py`` writes, whose ``cpu`` mapping holds each test's CPU.
PROBE_NAME = ".idle-probe.json"
#: The bar, beside the main checkout's coverage report,
#: for a tree whose branch cannot be read.
BASELINE_NAME = ".suite-cpu.json"
#: The same, for one branch: ``{branch}`` with each ``/`` written as ``--``.
BRANCH_BASELINE_NAME = ".suite-cpu.{branch}.json"
#: Each test's CPU at the last run passed, in the same two spellings.
TESTS_NAME = ".suite-cpu-tests.json"
BRANCH_TESTS_NAME = ".suite-cpu-tests.{branch}.json"

_SUITE = re.compile(r"<testsuite\b[^>]*>")
_ATTR = re.compile(r'\b(\w+)="([^"]*)"')
#: ``git rev-list --left-right --count`` output: the two counts, tab-separated.
_COUNTS = re.compile(r"(\d+)\s+(\d+)")


_CHECKOUT = runpy.run_path(str(ROOT / "scripts" / "git_checkout.py"))
main_checkout: Callable[[Path], Path] = _CHECKOUT["main_checkout"]
own_gitdir: Callable[[Path], Path] = _CHECKOUT["own_gitdir"]
branch: Callable[[Path], str | None] = _CHECKOUT["branch"]


def baseline_path(root: Path) -> Path:
    """Return the baseline file for the branch checked out in ``root``, beside its main checkout."""
    name = branch(root)
    if name is None:
        return main_checkout(root) / BASELINE_NAME
    return main_checkout(root) / BRANCH_BASELINE_NAME.format(branch=name.replace("/", "--"))


def tests_path(root: Path) -> Path:
    """Return the per-test record file for the branch checked out in ``root``, beside its main checkout."""
    name = branch(root)
    if name is None:
        return main_checkout(root) / TESTS_NAME
    return main_checkout(root) / BRANCH_TESTS_NAME.format(branch=name.replace("/", "--"))


def nearest(divergences: dict[str, tuple[int, int]]) -> str | None:
    """Return the branch nearest ``HEAD`` in history, or None with no candidates.

    ``divergences`` maps each candidate branch to the pair (commits on ``HEAD``
    not on the branch, commits on the branch not on ``HEAD``), as
    ``git rev-list --left-right --count HEAD...<branch>`` counts them. Branches
    tied on both counts go to the first by name.
    """
    if not divergences:
        return None
    return min(divergences, key=lambda name: (divergences[name], name))


def recorded_bars(main: Path) -> dict[str, Path]:
    """Return branch -> bar file for every branch with a bar beside the main checkout."""
    prefix, suffix = BRANCH_BASELINE_NAME.split("{branch}")
    return {
        path.name.removeprefix(prefix).removesuffix(suffix).replace("--", "/"): path
        for path in main.glob(f"{prefix}*{suffix}")
    }


def prune(bars: dict[str, Path], live: set[str]) -> list[str]:
    """Delete the bar of every branch not in ``live``; return the branches whose bar went, sorted."""
    gone = sorted(name for name in bars if name not in live)
    for name in gone:
        bars[name].unlink(missing_ok=True)
    return gone


def git(root: Path, *args: str, env: Mapping[str, str] | None = None) -> str | None:
    """Return what ``git args`` prints run in ``root`` under ``env``, or None when git is missing or fails.

    ``env`` is the whole environment git sees; None leaves it the process's own.
    """
    if shutil.which("git") is None:
        return None
    cmd = ["git", *args]
    done = subprocess.run(cmd, cwd=root, env=env, capture_output=True, text=True, check=False)  # noqa: S603
    return done.stdout if done.returncode == 0 else None


def live_branches(root: Path, env: Mapping[str, str] | None = None) -> set[str] | None:
    """Return the branches of ``root``'s repository as ``recorded_bars`` names them, or None when git cannot list them.

    A bar's file name writes ``/`` as ``--``, so a live branch whose name holds
    ``--`` is listed with ``/`` there, the name its bar is recorded under.
    """
    out = git(root, "for-each-ref", "--format=%(refname:lstrip=2)", "refs/heads", env=env)
    return None if out is None else {name.replace("--", "/") for name in out.split()}


def divergence(root: Path, name: str, env: Mapping[str, str] | None = None) -> tuple[int, int] | None:
    """Return (commits on ``HEAD`` not on branch ``name``, commits on it not on ``HEAD``), or None if git cannot say."""
    out = git(root, "rev-list", "--left-right", "--count", f"HEAD...refs/heads/{name}", env=env)
    match = None if out is None else _COUNTS.fullmatch(out.strip())
    if match is None:
        return None
    return int(match.group(1)), int(match.group(2))


def inherited_bar(root: Path, env: Mapping[str, str] | None = None) -> Path | None:
    """Return the bar of the recorded branch nearest ``root``'s ``HEAD``, or None.

    None when ``root``'s branch has a bar of its own, or no other recorded
    branch is one git can count commits against.
    """
    if baseline_path(root).is_file():
        return None
    own = branch(root)
    bars = {name: path for name, path in recorded_bars(main_checkout(root)).items() if name != own}
    divergences = {name: counts for name in bars if (counts := divergence(root, name, env)) is not None}
    near = nearest(divergences)
    return None if near is None else bars[near]


def bar_in_force(root: Path) -> Path:
    """Return the bar file a run in ``root`` is judged against: the inherited bar when there is one, else its own."""
    return inherited_bar(root) or baseline_path(root)


def suite_attrs(report: Path) -> dict[str, str]:
    """Return the ``<testsuite>`` element's attributes from a junit report."""
    match = _SUITE.search(report.read_text())
    if match is None:
        return {}
    return dict(_ATTR.findall(match.group(0)))


class Bar(NamedTuple):
    """A recorded bar: the CPU of the run that set it, and that run's wall time when it was recorded."""

    seconds: float
    wall: float | None


def read_bar(path: Path) -> Bar | None:
    """Return the bar recorded in ``path``, or None when nothing has been recorded."""
    if not path.is_file():
        return None
    recorded = json.loads(path.read_text())
    wall = recorded.get("wall")
    return Bar(float(recorded["seconds"]), None if wall is None else float(wall))


def read_wall(path: Path) -> float | None:
    """Return the wall time of the run that set the bar in ``path``, or None when there is no bar or it holds none."""
    bar = read_bar(path)
    return None if bar is None else bar.wall


def record(baseline: Path, bar: Bar) -> None:
    """Make ``bar`` the bar."""
    baseline.write_text(json.dumps({"seconds": bar.seconds, "wall": bar.wall}) + "\n")


def bar_to_meet(baseline: Path, parent: Path | None) -> tuple[Bar | None, bool]:
    """Return the bar a run is judged against and whether it is ``parent``'s, read only when ``baseline`` holds none."""
    last = read_bar(baseline)
    if last is not None or parent is None:
        return last, False
    inherited = read_bar(parent)
    return inherited, inherited is not None


def new_bar(run: Bar, last: Bar, *, inherited: bool) -> Bar | None:
    """Return the bar a passing run against ``last`` leaves recorded, or None to leave it as it is.

    A run cheaper than the bar, or one the owner accepted past the escalate
    band, becomes the bar. Any other pass against an inherited bar records
    that bar as the branch's own.
    """
    if run.seconds < last.seconds or run.seconds - last.seconds > ESCALATE:
        return run
    return last if inherited else None


def judge(seconds: float, last: float, *, accept: bool) -> tuple[bool, str]:
    """Return whether the run passes against ``last`` and the line saying why."""
    over = seconds - last
    if over >= REJECT:
        return False, f"suite {seconds:.1f}s CPU, bar {last:.1f}s: {over:+.1f}s, rejected (limit {REJECT:.0f}s)"
    if over > ESCALATE:
        if accept:
            return True, f"suite {seconds:.1f}s CPU, bar {last:.1f}s: {over:+.1f}s accepted by the owner"
        return False, f"suite {seconds:.1f}s CPU, bar {last:.1f}s: {over:+.1f}s, escalate to owner (--accept)"
    return True, f"[ok] suite {seconds:.1f}s CPU, bar {last:.1f}s ({over:+.1f}s)"


class PerTest(NamedTuple):
    """Where each test's CPU is read from and kept: the idle probe's ``probe`` report, the branch's ``record``."""

    record: Path
    probe: Path


class Breakdown(NamedTuple):
    """How a refused run's per-test CPU compares with the record of the last run the gate passed."""

    #: The tests the record does not hold, costliest first, at most ``LISTED``; and how many and their CPU in all.
    new: list[tuple[str, float]]
    new_count: int
    new_total: float
    #: The tests that rose most, with each one's rise, at most ``LISTED``.
    risers: list[tuple[str, float]]
    #: Over the tests both hold: their CPU then and now, how many rose, how many there are, the median of now over then.
    then_total: float
    now_total: float
    rose: int
    in_both: int
    median_ratio: float | None

    @property
    def together(self) -> bool:
        """Whether more than half of the tests both hold rose: the host or a cost they share, not one test."""
        return self.rose * 2 > self.in_both


def breakdown(then: dict[str, float], now: dict[str, float]) -> Breakdown:
    """Compare this run's per-test CPU ``now`` with the record ``then``."""
    new = sorted(((name, cpu) for name, cpu in now.items() if name not in then), key=lambda one: (-one[1], one[0]))
    both = [name for name in now if name in then]
    rises = sorted(((name, now[name] - then[name]) for name in both), key=lambda one: (-one[1], one[0]))
    ratios = [now[name] / then[name] for name in both if then[name] > 0]
    return Breakdown(
        new=new[:LISTED],
        new_count=len(new),
        new_total=sum(cpu for _, cpu in new),
        risers=[one for one in rises[:LISTED] if one[1] > 0],
        then_total=sum(then[name] for name in both),
        now_total=sum(now[name] for name in both),
        rose=sum(1 for _, rise in rises if rise > 0),
        in_both=len(both),
        median_ratio=statistics.median(ratios) if ratios else None,
    )


def breakdown_lines(found: Breakdown) -> list[str]:
    """Return the lines a refusal prints about where the CPU went."""
    lines = [f"{found.new_count} tests not in the record, {found.new_total:.2f}s CPU in all; costliest:"]
    lines.extend(f"  {name}: {cpu:.3f}s" for name, cpu in found.new)
    lines.append("tests that rose most:")
    lines.extend(f"  {name}: {rise:+.3f}s" for name, rise in found.risers)
    ratio = "no median" if found.median_ratio is None else f"median now over then {found.median_ratio:.2f}"
    lines.append(
        f"tests in both: {found.then_total:.2f}s then, {found.now_total:.2f}s now;"
        f" {found.rose} of {found.in_both} rose; {ratio}"
    )
    if found.together:
        lines.append(
            "most tests rose together: the host or a cost they share, not one test, so rerun before investigating"
        )
    return lines


def probe_cpu(probe: Path) -> dict[str, float]:
    """Return each test's CPU from the idle probe's report, empty when there is no report or it holds none."""
    if not probe.is_file():
        return {}
    return {name: float(cpu) for name, cpu in json.loads(probe.read_text(encoding="utf-8")).get("cpu", {}).items()}


def read_record(record: Path) -> dict[str, float] | None:
    """Return the per-test CPU of the last run passed, or None when none is kept."""
    if not record.is_file():
        return None
    return {name: float(cpu) for name, cpu in json.loads(record.read_text(encoding="utf-8")).items()}


def keep_readings(per_test: PerTest | None) -> None:
    """Make this run's per-test CPU the record, when the probe reported any."""
    if per_test is None:
        return
    readings = probe_cpu(per_test.probe)
    if readings:
        per_test.record.write_text(json.dumps(readings, sort_keys=True) + "\n", encoding="utf-8")


def explain(per_test: PerTest | None) -> None:
    """Print where a refused run's CPU went, when there is a record and a probe report to compare."""
    if per_test is None:
        return
    then = read_record(per_test.record)
    now = probe_cpu(per_test.probe)
    if then is not None and now:
        print("\n".join(breakdown_lines(breakdown(then, now))))


class Measured(NamedTuple):
    """What a run measured: the CPU its stamp holds, None when it holds none, and where its per-test CPU is."""

    cpu: float | None
    per_test: PerTest | None = None


def timed(report: Path, measured: Measured) -> Bar | None:
    """Return the run as a bar: its CPU and its green report's wall time, or None, after saying why, if unjudgeable."""
    if not report.is_file():
        print(f"{report}: no junit report; the suite must run before this gate")
        return None
    attrs = suite_attrs(report)
    if "time" not in attrs:
        print(f"{report}: no <testsuite time=...> in the report; nothing was measured")
        return None
    if attrs.get("failures", "0") != "0" or attrs.get("errors", "0") != "0":
        print(f"{report}: suite red, CPU not judged")
        return None
    if measured.cpu is None:
        print("the run stamp holds no CPU figure; nothing was measured")
        return None
    return Bar(measured.cpu, float(attrs["time"]))


def check(report: Path, baseline: Path, measured: Measured, *, accept: bool = False, parent: Path | None = None) -> int:
    """Refuse a run that spent more CPU than the bar by more than ESCALATE seconds.

    The run's cost is ``measured.cpu``, the figure its stamp holds; None means
    the stamp held none, and nothing was measured. That figure is what is
    judged and what is recorded, with the report's wall time beside it. A
    passing run cheaper than the bar records itself as the bar; one dearer
    leaves the bar where it is. A red report (failures or errors non-zero) is
    not judged and not recorded. ``accept`` records a run in the escalate band;
    a run at or past REJECT over the bar is refused either way.

    With no bar in ``baseline``, the run is judged against ``parent``'s, and a
    pass records into ``baseline`` the cheaper of the run and that bar; a
    refused run records nothing. With neither, the run seeds ``baseline``.

    A pass keeps ``measured.per_test``'s readings as the record. A refusal
    leaves the record as it was and prints where the CPU went against it.
    """
    run = timed(report, measured)
    if run is None:
        return 1
    last, inherited = bar_to_meet(baseline, parent)
    if last is None:
        record(baseline, run)
        keep_readings(measured.per_test)
        print(f"[ok] suite {run.seconds:.1f}s CPU, no baseline yet: recorded as the bar")
        return 0
    if inherited:
        print(f"no bar for this branch yet: judged against {parent}")
    passed, line = judge(run.seconds, last.seconds, accept=accept)
    print(line)
    if not passed:
        explain(measured.per_test)
        return 1
    kept = new_bar(run, last, inherited=inherited)
    if kept is not None:
        record(baseline, kept)
    keep_readings(measured.per_test)
    return 0


def stamped_cpu(stamp: Path) -> float | None:
    """Return the CPU the run stamp recorded at session finish, None when it recorded none."""
    if not stamp.is_file():
        return None
    figure = json.loads(stamp.read_text(encoding="utf-8")).get("cpu")
    return None if figure is None else float(figure)


def main(argv: list[str] | None = None, env: Mapping[str, str] | None = None) -> int:
    """CLI: optional ``--accept``; report, stamp and probe report are this tree's, the bar and record its branch's.

    ``env`` is the environment every ``git`` call runs under; None leaves it the process's own.

    The bars of branches git no longer lists are deleted first; when git cannot
    list branches, none is deleted. A branch with no bar of its own is judged
    against the bar of the recorded branch nearest it.
    """
    args = sys.argv[1:] if argv is None else argv
    live = live_branches(ROOT, env)
    if live is not None:
        for name in prune(recorded_bars(main_checkout(ROOT)), live):
            print(f"bar of deleted branch {name} removed")
    measured = Measured(stamped_cpu(ROOT / STAMP_NAME), PerTest(tests_path(ROOT), ROOT / PROBE_NAME))
    return check(
        ROOT / REPORT_NAME, baseline_path(ROOT), measured, accept="--accept" in args, parent=inherited_bar(ROOT, env)
    )


if __name__ == "__main__":
    sys.exit(main())
