#!/usr/bin/env python3
"""Gate: no test makes more than LIMIT Python function calls, setup and teardown included.

The reading is the number of functions the interpreter starts, in any thread,
across the test (``scripts/pytest_plugins/call_count.py``): work done, not time
taken, so it is the same on any machine and needs no record and no list.

Each test file is run alone, in a pytest process of its own, one file after
another, given to pytest twice with ``--keep-duplicates``. The first pass pays
what the process does once, an import or a cache the code under test keeps,
and the gate reads the last pass, so that is charged to no test. A fixture of
any scope wider than one test is built again for the last pass and counted
apart from the test it was built in; each test that asks for it is charged an
equal share of it, rounded up, so a fixture one test asks for is that test's
in full. A test whose own count and shares together are over
``LIMIT`` is refused by node id; a test at exactly ``LIMIT`` passes. A file
whose run is red fails the gate and is not judged; a file with no offline test
selected passes. The gate exits 1 when any test is refused or any run is red,
after listing every refusal costliest first and the number of refusals and of
files judged.

Only offline test files are run: ``tests/**/test_*.py`` outside ``tests/e2e/``
and ``tests/js/``, so the pre-commit hook can pass it any staged path.

Usage: ``python scripts/gates/testing/check_test_calls.py [path ...]``. With no
path it judges the test files that differ from ``HEAD``, staged, unstaged or
untracked; ``--all`` judges every offline test file.
"""

from __future__ import annotations

import argparse
import json
import os
import shlex
import subprocess
import sys
import tempfile
from collections.abc import Callable
from pathlib import Path, PurePosixPath
from typing import TYPE_CHECKING, NamedTuple

if TYPE_CHECKING:
    from collections.abc import Sequence

ROOT = Path(__file__).resolve().parent.parent.parent.parent

#: The most Python function calls one test may make.
LIMIT = 36_000

#: The marker selection of the offline suite, as the Makefile spells it.
OFFLINE_MARKERS = "not live and not e2e"

#: Where the plugin lives, so a pytest process started here can load it by name.
PLUGINS = ROOT / "scripts" / "pytest_plugins"

#: The exit status pytest gives a green session, and one that selected no test.
GREEN = 0
NO_TESTS = 5

#: Directories under ``tests/`` whose files this gate does not run.
SKIPPED = ("e2e", "js")

#: How many trailing lines of a red run's output are printed with it.
TAIL = 15


class Shared(NamedTuple):
    """A fixture the tests of one file share: its name, the calls it cost, the tests that ask for it."""

    fixture: str
    calls: int
    tests: list[str]


class Report(NamedTuple):
    """What the plugin wrote for one file: pytest's exit status, the readings of each pass, the shared fixtures."""

    exitstatus: int
    passes: list[dict[str, int]]
    shared: Sequence[Shared] = ()


class Refusal(NamedTuple):
    """A test over the limit, the calls it is charged, and how many of them are its shares of fixtures."""

    node: str
    calls: int
    shares: int = 0


class Verdict(NamedTuple):
    """What a sweep decided: the refused tests costliest first, the files whose run was red, the files judged."""

    refused: list[Refusal]
    red: list[str]
    judged: int

    @property
    def code(self) -> int:
        """Return the exit code: 1 when any test was refused or any run was red."""
        return 1 if self.refused or self.red else 0


#: Runs one test file and returns what the plugin reported, or None when it reported nothing.
Runner = Callable[[str], Report | None]


def offline_test_file(path: str) -> bool:
    """Return whether ``path`` is ``tests/**/test_*.py`` outside the browser and JavaScript suites."""
    candidate = PurePosixPath(path)
    if not candidate.is_relative_to("tests") or any(candidate.is_relative_to(f"tests/{one}") for one in SKIPPED):
        return False
    return candidate.match("test_*.py")


def last_readings(passes: list[dict[str, int]]) -> dict[str, int]:
    """Return each test's count from the last pass that ran it."""
    readings: dict[str, int] = {}
    for one in passes:
        readings.update(one)
    return readings


def shares(shared: Sequence[Shared]) -> dict[str, int]:
    """Return, per test, the sum of its equal shares of the fixtures it asks for, each share rounded up."""
    owed: dict[str, int] = {}
    for one in shared:
        for node in one.tests:
            owed[node] = owed.get(node, 0) - (-one.calls // len(one.tests))
    return owed


def refusals(report: Report) -> list[Refusal]:
    """Return the tests of one green report whose own count and shares together are over ``LIMIT``."""
    owed = shares(report.shared)
    charged = [
        Refusal(node, calls + owed.get(node, 0), owed.get(node, 0))
        for node, calls in last_readings(report.passes).items()
    ]
    return [one for one in charged if one.calls > LIMIT]


def judge(paths: Sequence[str], runner: Runner) -> Verdict:
    """Run each offline test file in ``paths`` through ``runner``, one at a time, and judge what it reports."""
    refused: list[Refusal] = []
    red: list[str] = []
    judged = 0
    for path in filter(offline_test_file, paths):
        report = runner(path)
        if report is None or report.exitstatus not in (GREEN, NO_TESTS):
            red.append(path)
            continue
        judged += 1
        refused.extend(refusals(report))
    refused.sort(key=lambda one: (-one.calls, one.node))
    return Verdict(refused, red, judged)


def lines(verdict: Verdict) -> list[str]:
    """Return what the gate prints: each red file, each refusal costliest first, then the totals."""
    out = [f"{path}: run red, not judged" for path in verdict.red]
    out.extend(
        f"{one.node}: {one.calls} calls, over {LIMIT}"
        + (f" ({one.shares} its share of fixtures)" if one.shares else "")
        for one in verdict.refused
    )
    out.append(f"{len(verdict.refused)} refused, {verdict.judged} files judged, {len(verdict.red)} red")
    return out


def pytest_args(path: str, report: Path) -> list[str]:
    """Return the arguments of the pytest process that runs ``path`` twice and writes ``report``."""
    return [
        path,
        path,
        "--keep-duplicates",
        "--no-cov",
        "-p",
        "no:cacheprovider",
        "-m",
        OFFLINE_MARKERS,
        "-p",
        "call_count",
        f"--call-count-report={report}",
        "-q",
    ]


def run_file(path: str) -> Report | None:
    """Run ``path`` twice in one pytest process of its own and return what the plugin reported, or None.

    The arguments travel in ``PYTEST_ADDOPTS`` so the command line is the
    fixed ``python -m pytest``; the output of a run that is red is printed
    to its last lines.
    """
    with tempfile.TemporaryDirectory() as scratch:
        report = Path(scratch) / "calls.json"
        paths = [str(PLUGINS), *filter(None, [os.environ.get("PYTHONPATH")])]
        env = {
            **os.environ,
            "PYTHONPATH": os.pathsep.join(paths),
            "PYTEST_ADDOPTS": shlex.join(pytest_args(path, report)),
        }
        done = subprocess.run(
            [sys.executable, "-m", "pytest"], cwd=ROOT, env=env, capture_output=True, text=True, check=False
        )
        written = json.loads(report.read_text(encoding="utf-8")) if report.is_file() else None
    if written is None or int(written["exitstatus"]) not in (GREEN, NO_TESTS):
        print("\n".join(done.stdout.splitlines()[-TAIL:] + done.stderr.splitlines()[-TAIL:]))
    if written is None:
        return None
    shared = [Shared(one["fixture"], int(one["calls"]), list(one["tests"])) for one in written.get("shared", [])]
    return Report(int(written["exitstatus"]), written["passes"], shared)


def changed_files() -> list[str]:
    """Return the existing paths that differ from ``HEAD``: staged, unstaged or untracked.

    A deleted path, and the old name of a renamed one, no longer exist and are
    left out.
    """
    done = subprocess.run(
        ["/usr/bin/git", "status", "--porcelain=v1", "-z", "--untracked-files=all"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=True,
    )
    entries = iter(done.stdout.split("\0"))
    changed: set[str] = set()
    for entry in entries:
        if not entry:
            continue
        if entry[0] in "RC" or entry[1] in "RC":
            next(entries, None)
        changed.add(entry[3:])
    return sorted(path for path in changed if (ROOT / path).is_file())


def relative(path: str) -> str:
    """Return ``path`` relative to the root when it is an absolute path inside it, else as given."""
    given = Path(path)
    return given.relative_to(ROOT).as_posix() if given.is_absolute() and given.is_relative_to(ROOT) else path


def every_file() -> list[str]:
    """Return every offline test file in the tree, sorted."""
    found = (path.relative_to(ROOT).as_posix() for path in (ROOT / "tests").rglob("test_*.py"))
    return sorted(filter(offline_test_file, found))


def main(argv: Sequence[str] | None = None) -> int:
    """CLI: judge the files named, the files that differ from ``HEAD``, or with ``--all`` every offline test file."""
    parser = argparse.ArgumentParser(description="Refuse any test that makes more Python function calls than LIMIT.")
    parser.add_argument("--all", action="store_true", help="judge every offline test file")
    parser.add_argument("paths", nargs="*", help="test files to judge; none means the files that differ from HEAD")
    args = parser.parse_args(argv)
    paths = every_file() if args.all else [relative(path) for path in args.paths] or changed_files()
    verdict = judge(paths, run_file)
    print("\n".join(lines(verdict)))
    return verdict.code


if __name__ == "__main__":
    sys.exit(main())
