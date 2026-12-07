"""Where every store lands: in the one folder ``HQPTUNER_STATE_DIR`` names, or in the default folder when it names none.

Each case clears every ``HQPTUNER_*`` variable first, the conftest state guard's included, so the folder a ``Config``
resolves is the one the case set and nothing else. No case writes a store; each only constructs a ``Config`` and reads
its paths.
"""

import os
from pathlib import Path

import pytest

from hqptuner import config as hqp_config
from hqptuner.config import (
    AUTOPILOT_STORE,
    BACKUP_STORE,
    CONNECTION_STORE,
    DESCRIPTION_STORE,
    FAVORITES_STORE,
    LIVE_PRESET_STORE,
    MATRIX_MODE_STORE,
    NARROWING_STORE,
    PRESET_STORE,
    Config,
    Store,
)
from hqptuner.paths import user_data_dir

#: The checkout's own ``state/`` folder, beside the package, where a source run keeps its stores.
CHECKOUT_STATE = Path(hqp_config.__file__).resolve().parent.parent / "state"

#: The home directory a frozen default resolves against, so no case reads the machine's own (docs/testing.md rule 16).
HOME = "/home/u"

#: Every variable that once moved one store on its own, beside the store it moved.
FORMER_VARIABLES = [
    ("HQPTUNER_CONNECTION_FILE", CONNECTION_STORE),
    ("HQPTUNER_BACKUP_DIR", BACKUP_STORE),
    ("HQPTUNER_PRESET_DIR", PRESET_STORE),
    ("HQPTUNER_LIVE_PRESET_FILE", LIVE_PRESET_STORE),
    ("HQPTUNER_FAVORITES_FILE", FAVORITES_STORE),
    ("HQPTUNER_NARROWING_FILE", NARROWING_STORE),
    ("HQPTUNER_DESCRIPTION_FILE", DESCRIPTION_STORE),
    ("HQPTUNER_MATRIX_MODE_FILE", MATRIX_MODE_STORE),
    ("HQPTUNER_AUTOPILOT_FILE", AUTOPILOT_STORE),
]

#: The two ways of naming no folder.
NO_FOLDER = [None, ""]


@pytest.fixture(autouse=True)
def _no_hqptuner_env(monkeypatch: pytest.MonkeyPatch) -> None:
    """Drop every ``HQPTUNER_*`` variable and pin the home directory a frozen default resolves under."""
    for name in [name for name in os.environ if name.startswith("HQPTUNER_")]:
        monkeypatch.delenv(name, raising=False)
    monkeypatch.delenv("XDG_DATA_HOME", raising=False)
    monkeypatch.delenv("LOCALAPPDATA", raising=False)
    monkeypatch.setenv("HOME", HOME)


def _name_folder(monkeypatch: pytest.MonkeyPatch, value: str | None) -> None:
    """Set ``HQPTUNER_STATE_DIR`` to ``value``, or leave it unset for ``None``."""
    if value is not None:
        monkeypatch.setenv("HQPTUNER_STATE_DIR", value)


@pytest.mark.parametrize("frozen", [False, True], ids=["source", "frozen"])
@pytest.mark.parametrize("store", Config.STORES, ids=lambda store: store.attr)
def test_a_named_folder_holds_every_store_under_its_own_name(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, store: Store, *, frozen: bool
) -> None:
    monkeypatch.setenv("HQPTUNER_STATE_DIR", str(tmp_path))
    assert getattr(Config(frozen=frozen), store.attr) == tmp_path / store.name


@pytest.mark.parametrize("value", NO_FOLDER, ids=["unset", "empty"])
@pytest.mark.parametrize("store", Config.STORES, ids=lambda store: store.attr)
def test_a_source_run_naming_no_folder_keeps_every_store_in_the_checkouts_state_folder(
    monkeypatch: pytest.MonkeyPatch, store: Store, value: str | None
) -> None:
    _name_folder(monkeypatch, value)
    assert getattr(Config(frozen=False), store.attr) == CHECKOUT_STATE / store.name


@pytest.mark.parametrize("value", NO_FOLDER, ids=["unset", "empty"])
@pytest.mark.parametrize("store", Config.STORES, ids=lambda store: store.attr)
def test_a_frozen_build_naming_no_folder_keeps_every_store_in_the_users_data_folder(
    monkeypatch: pytest.MonkeyPatch, store: Store, value: str | None
) -> None:
    _name_folder(monkeypatch, value)
    assert getattr(Config(frozen=True), store.attr) == user_data_dir() / store.name


@pytest.mark.parametrize(("variable", "store"), FORMER_VARIABLES, ids=[variable for variable, _ in FORMER_VARIABLES])
def test_a_former_per_store_variable_moves_no_store(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, variable: str, store: Store
) -> None:
    folder = tmp_path / "folder"
    monkeypatch.setenv("HQPTUNER_STATE_DIR", str(folder))
    monkeypatch.setenv(variable, str(tmp_path / "elsewhere"))
    assert getattr(Config(), store.attr) == folder / store.name


@pytest.mark.parametrize(
    ("attr", "variable", "expected"),
    [
        ("debug_log", None, None),
        ("junkcal_dir", None, None),
        ("debug_log", "HQPTUNER_DEBUG_LOG", Path("/opt/audit.jsonl")),
        ("junkcal_dir", "HQPTUNER_JUNKCAL_DIR", Path("/opt/junkcal")),
    ],
    ids=["debug_log off", "junkcal_dir off", "debug_log set", "junkcal_dir set"],
)
def test_a_named_folder_switches_on_no_opt_in_subsystem(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, attr: str, variable: str | None, expected: Path | None
) -> None:
    monkeypatch.setenv("HQPTUNER_STATE_DIR", str(tmp_path))
    if variable is not None:
        monkeypatch.setenv(variable, str(expected))
    assert getattr(Config(), attr) == expected
