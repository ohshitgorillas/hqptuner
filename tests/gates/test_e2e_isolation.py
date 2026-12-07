"""The gate that holds the browser e2e stack to redirecting every path the app writes.

``scripts/gates/testing/check_e2e_isolation.py`` reads ``hqptuner/config.py`` and
``tests/e2e/support/stack.py`` as text. A ``Path`` field on ``Config`` that reads
an ``HQPTUNER_*`` variable needs that variable set in ``_app_env``; one that reads
none passes only as a store, because a store resolves inside the state folder.

Cases drive ``failures(config_source, stack_source, exempt)`` on literal sources
and assert how many failure lines come back.
"""

import importlib.util
from pathlib import Path
from types import ModuleType

import pytest
from narrow import FixtureError

#: The checkout this test file sits in.
REPO_ROOT = Path(__file__).resolve().parents[2]

#: The gate script under test, found relative to this file: it lives outside any package.
GATE_PATH = REPO_ROOT / "scripts" / "gates" / "testing" / "check_e2e_isolation.py"


def _load_gate_module() -> ModuleType:
    spec = importlib.util.spec_from_file_location("check_e2e_isolation_under_test", GATE_PATH)
    if spec is None or spec.loader is None:
        raise FixtureError(reason=f"no importable module at {GATE_PATH}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


FAILURES = _load_gate_module().failures

#: A ``config.py`` whose state folder reads ``HQPTUNER_STATE_DIR`` and whose two stores read no variable.
STORE_CONFIG = '''
from dataclasses import dataclass, field
from pathlib import Path
from typing import NamedTuple


class Store(NamedTuple):
    attr: str
    name: str


BACKUP_STORE = Store("backup_dir", "backups")
CONNECTION_STORE = Store("connection_file", "connection.json")


@dataclass
class Config:
    """Runtime knobs."""

    host: str = field(default_factory=lambda: _env("HOST", "127.0.0.1"))
    state_dir: Path = field(default_factory=lambda: Path(_env("STATE_DIR", "")))
    backup_dir: Path = _UNSET_PATH
    connection_file: Path = _UNSET_PATH
'''

#: The same config with one more ``Path`` field that reads no variable and is no store.
STRAY_FIELD_CONFIG = STORE_CONFIG + "    scratch_dir: Path = _UNSET_PATH\n"

#: A stack whose ``_app_env`` redirects the state folder and no store on its own.
FOLDER_STACK = '''
import os


def _app_env(port, tmp):
    """The app's configuration."""
    return {**os.environ, "HQPTUNER_LISTEN_PORT": str(port), "HQPTUNER_STATE_DIR": str(tmp)}
'''

#: A stack whose ``_app_env`` leaves the state folder at its default.
UNSET_FOLDER_STACK = '''
import os


def _app_env(port, tmp):
    """The app's configuration."""
    return {**os.environ, "HQPTUNER_LISTEN_PORT": str(port)}
'''


@pytest.mark.parametrize(
    ("stack", "count"),
    [(FOLDER_STACK, 0), (UNSET_FOLDER_STACK, 1)],
    ids=["folder redirected", "folder left unset"],
)
def test_a_stack_passes_by_redirecting_the_state_folder_alone_when_the_stores_read_no_variable(
    stack: str, count: int
) -> None:
    assert len(FAILURES(STORE_CONFIG, stack, {})) == count


def test_a_path_field_reading_no_variable_that_is_no_store_fails() -> None:
    assert len(FAILURES(STRAY_FIELD_CONFIG, FOLDER_STACK, {})) == 1
