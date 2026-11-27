"""Checks that refuse a result file an earlier run left behind.

A run that is killed or crashes leaves the previous run's result files on disk,
and a check reading them would pass on old results. Each run therefore stamps
its start: ``scripts/pytest_plugins/run_stamp.py`` is a pytest plugin loaded
with ``-p run_stamp`` whose session-start hook writes ``.pytest-run.json`` in
the run's root directory. ``scripts/gates/testing/check_fresh_reports.py``
offers ``check(stamp, reports) -> int``: 1 when a report is missing or older
than the run the stamp records, 0 otherwise, naming each offending report on
stdout.

What the stamp holds is the plugin's own business, so every case gets its stamp
from the plugin's own session-start hook, handed a real pytest ``Session``
rooted in a throwaway directory, once for each run, and observes it only through
the gate. A run that crashes is one whose start hook ran and nothing after it
did, so no later hook is called. Starting a whole pytest run for the stamp costs
hundreds of thousands of function calls and adds nothing to what the hook writes.
"""

import importlib.util
from collections.abc import Callable
from pathlib import Path
from types import ModuleType

import pytest
import run_stamp
from narrow import FixtureError

#: The gate script under test, found relative to this file rather than through
#: an import: it lives in ``scripts/gates/testing/``, outside any package.
GATE_PATH = Path(__file__).resolve().parents[3] / "scripts" / "gates" / "testing" / "check_fresh_reports.py"


def _load_gate() -> ModuleType:
    spec = importlib.util.spec_from_file_location("check_fresh_reports_under_test", GATE_PATH)
    if spec is None or spec.loader is None:
        raise FixtureError(reason=f"no importable module at {GATE_PATH}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


CHECK: Callable[[Path, list[Path]], int] = _load_gate().check

#: The stamp's file name, in the root directory of the run that writes it.
STAMP = ".pytest-run.json"

#: Two of the result files the gate reads after a run.
JUNIT = ".pytest-junit.xml"
COVERAGE = ".coverage.json"


#: The pytest setting that stops a config loading every plugin the environment installs.
PLUGIN_AUTOLOAD = "PYTEST_DISABLE_PLUGIN_AUTOLOAD"


@pytest.fixture
def session(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> pytest.Session:
    """A pytest session rooted in the throwaway directory, its config loading none of the environment's plugins.

    The directory is also the working directory, so the config finds no ini file
    above it to read and no conftest to load.
    """
    monkeypatch.setenv(PLUGIN_AUTOLOAD, "1")
    monkeypatch.chdir(tmp_path)
    return pytest.Session.from_config(pytest.Config.fromdictargs({}, ["--rootdir", str(tmp_path)]))


def _start_run(session: pytest.Session) -> Path:
    """Starts a run in the session's root through the plugin's start hook; the stamp path in that root."""
    run_stamp.pytest_sessionstart(session)
    return session.config.rootpath / STAMP


def test_reports_the_last_run_left_fail_the_check_once_a_run_that_crashes_has_started(session: pytest.Session) -> None:
    _start_run(session)
    reports = [(session.config.rootpath / name) for name in (JUNIT, COVERAGE)]
    for report in reports:
        report.write_text("{}", encoding="utf-8")
    stamp = _start_run(session)
    assert CHECK(stamp, reports) == 1
