"""What the call-count gate refuses.

``scripts/gates/testing/check_test_calls.py`` runs each offline test file it is
given in a pytest process of its own, twice in that process, and reads what
``scripts/pytest_plugins/call_count.py`` reports: the session's exit status and,
per pass, the number of Python function calls each test made. ``judge(paths,
runner) -> Verdict`` takes the per-file runner as an argument, so these cases
hand in a runner that answers from a table and no case starts pytest. The
verdict lists the refused tests costliest first, the files whose run was red,
and the number of files judged; ``code`` is the exit code.

A test over 36,000 calls is refused and a test at exactly 36,000 passes. A red
run fails the gate and is not judged; a run that selected no test passes. When
the passes differ the last one is read. A path that is not an offline test file
is not run.
"""

import importlib.util
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from types import ModuleType
from typing import Protocol

import pytest
from narrow import FixtureError

#: The gate script under test, found relative to this file rather than through
#: an import: it lives in ``scripts/gates/testing/``, outside any package.
GATE_PATH = Path(__file__).resolve().parents[3] / "scripts" / "gates" / "testing" / "check_test_calls.py"


def _load_gate() -> ModuleType:
    spec = importlib.util.spec_from_file_location("check_test_calls_under_test", GATE_PATH)
    if spec is None or spec.loader is None:
        raise FixtureError(reason=f"no importable module at {GATE_PATH}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


GATE = _load_gate()

Passes = list[dict[str, int]]


class Refusal(Protocol):
    """A refused test as the gate reports it."""

    node: str
    calls: int


class Verdict(Protocol):
    """What the gate decided, as the cases read it."""

    refused: list[Refusal]
    red: list[str]
    judged: int

    @property
    def code(self) -> int:
        """The exit code."""


class Report(Protocol):
    """What one file's run reported."""


MAKE_REPORT: Callable[[int, Passes], Report] = GATE.Report
JUDGE: Callable[[Sequence[str], Callable[[str], Report | None]], Verdict] = GATE.judge
OFFLINE_TEST_FILE: Callable[[str], bool] = GATE.offline_test_file

#: The exit status pytest gives a green session, a red one and one that selected no test.
GREEN = 0
RED = 1
NO_TESTS = 5

FILE = "tests/api/test_one.py"
OTHER_FILE = "tests/api/test_two.py"
NODE = f"{FILE}::test_a"
OTHER_NODE = f"{FILE}::test_b"
THIRD_NODE = f"{OTHER_FILE}::test_c"

Runs = Mapping[str, tuple[int, Passes] | None]


def runner_of(runs: Runs) -> Callable[[str], Report | None]:
    """Return a runner that answers each file from ``runs``, None standing for a run that wrote no report."""

    def run(path: str) -> Report | None:
        answer = runs[path]
        return None if answer is None else MAKE_REPORT(*answer)

    return run


def judged(runs: Runs, paths: list[str] | None = None) -> Verdict:
    """Return the gate's verdict over ``paths``, every file of ``runs`` by default."""
    return JUDGE(list(runs) if paths is None else paths, runner_of(runs))


@pytest.mark.parametrize(
    ("exitstatus", "passes", "code"),
    [
        (GREEN, [{NODE: 35_999}, {NODE: 35_999}], 0),
        (GREEN, [{NODE: 36_000}, {NODE: 36_000}], 0),
        (GREEN, [{NODE: 36_001}, {NODE: 36_001}], 1),
        (NO_TESTS, [], 0),
        (RED, [{NODE: 100}], 1),
    ],
    ids=["under the line", "at the line", "over the line", "no test selected", "a red run"],
)
def test_the_gate_fails_only_for_a_test_over_the_limit_or_a_red_run(
    *, exitstatus: int, passes: Passes, code: int
) -> None:
    assert judged({FILE: (exitstatus, passes)}).code == code


def test_a_refusal_names_the_test_and_its_count() -> None:
    assert [(r.node, r.calls) for r in judged({FILE: (GREEN, [{NODE: 40_000}, {NODE: 40_000}])}).refused] == [
        (NODE, 40_000)
    ]


@pytest.mark.parametrize(
    ("passes", "refused"),
    [
        ([{NODE: 50_000}, {NODE: 100}], []),
        ([{NODE: 100}, {NODE: 50_000}], [NODE]),
    ],
    ids=["the first pass was the dear one", "the last pass was the dear one"],
)
def test_a_test_is_judged_on_its_last_pass(passes: Passes, refused: list[str]) -> None:
    assert [r.node for r in judged({FILE: (GREEN, passes)}).refused] == refused


def test_refusals_are_listed_costliest_first_across_files() -> None:
    runs = {
        FILE: (GREEN, [{NODE: 40_000, OTHER_NODE: 90_000}]),
        OTHER_FILE: (GREEN, [{THIRD_NODE: 60_000}]),
    }
    assert [r.node for r in judged(runs).refused] == [OTHER_NODE, THIRD_NODE, NODE]


def test_a_red_run_is_named() -> None:
    assert judged({FILE: (RED, []), OTHER_FILE: (GREEN, [])}).red == [FILE]


def test_a_run_that_wrote_no_report_is_red() -> None:
    assert judged({FILE: None}).red == [FILE]


def test_a_red_run_is_not_judged_and_does_not_stop_the_next_file_being_judged() -> None:
    runs = {FILE: (RED, [{NODE: 90_000}]), OTHER_FILE: (GREEN, [{THIRD_NODE: 40_000}])}
    assert [r.node for r in judged(runs).refused] == [THIRD_NODE]


def test_every_green_file_is_counted_as_judged() -> None:
    runs = {FILE: (GREEN, [{NODE: 1}]), OTHER_FILE: (NO_TESTS, []), "tests/test_red.py": (RED, [])}
    assert judged(runs).judged == 2


@pytest.mark.parametrize(
    ("path", "offline"),
    [
        ("tests/api/test_one.py", True),
        ("tests/test_top.py", True),
        ("tests/gates/testing/test_deep.py", True),
        ("tests/e2e/test_browser.py", False),
        ("tests/e2e/engine/test_browser.py", False),
        ("tests/js/test_unit.py", False),
        ("tests/api/conftest.py", False),
        ("tests/support/fake_http.py", False),
        ("scripts/test_script.py", False),
        ("hqptuner/test_inside.py", False),
        ("tests/api/test_one.js", False),
        ("README.md", False),
    ],
)
def test_only_an_offline_test_file_is_one_the_gate_runs(path: str, *, offline: bool) -> None:
    assert OFFLINE_TEST_FILE(path) == offline


def test_a_path_that_is_not_an_offline_test_file_is_never_run() -> None:
    asked: list[str] = []

    def run(path: str) -> None:
        asked.append(path)

    JUDGE(["tests/e2e/test_browser.py", "README.md", FILE, "tests/js/test_unit.py"], run)
    assert asked == [FILE]
