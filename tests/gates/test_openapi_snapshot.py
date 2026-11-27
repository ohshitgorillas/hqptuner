"""The gate that pins the REST surface to a committed OpenAPI snapshot.

``scripts/gates/check_openapi.py`` renders the live app's OpenAPI document as
stable JSON text and compares it with the committed snapshot. A route added,
removed, or reshaped without regenerating the snapshot is what the gate is for,
so the observable contract is four things a caller can see: the text ``render``
produces, the diff lines ``compare`` hands back, the int ``check`` returns
alongside what it puts on stdout, and what ``main`` does with the committed
snapshot path.

Everything up to and including the write path is pure text and disk work, so
those cases use synthetic mappings and ``tmp_path`` and never build the app.
``main`` takes the function that renders the surface, so its cases hand it one
that returns a known text. No case renders the real app's document: one render
is the pydantic schema generation of every route, several times what a test may
cost, and the gate itself renders it on every run. What the render is made of
is pinned a piece at a time instead: ``surface_of`` on an app with one route,
and what the app ``surface_config`` builds serves, whatever the environment
says about the audit log and the credentials.

The seams are ``render``, ``compare``, ``check``, ``main``, ``surface_of``,
``surface_config`` and the module-level ``SNAPSHOT`` path.
"""

import importlib.util
import json
from collections.abc import Callable
from http import HTTPStatus
from pathlib import Path
from types import ModuleType

import pytest
from fastapi import FastAPI
from narrow import FixtureError
from state_import import bare_client

#: The checkout this test file sits in.
REPO_ROOT = Path(__file__).resolve().parents[2]

#: The gate script under test, found relative to this file rather than through
#: an import: it lives in ``scripts/gates/``, outside any package.
GATE_PATH = REPO_ROOT / "scripts" / "gates" / "check_openapi.py"


def _load_gate_module() -> ModuleType:
    spec = importlib.util.spec_from_file_location("check_openapi_under_test", GATE_PATH)
    if spec is None or spec.loader is None:
        raise FixtureError(reason=f"no importable module at {GATE_PATH}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


GATE = _load_gate_module()

#: A mapping whose keys are out of order at both levels, so the rendered text
#: says whether ordering is imposed all the way down.
UNSORTED = {"b": 1, "a": {"z": 1, "y": 2}}

#: The same mapping built in a different insertion order.
UNSORTED_OTHER_ORDER = {"a": {"y": 2, "z": 1}, "b": 1}

#: Two texts that differ in one line, for the diff cases.
COMMITTED = '{\n  "a": 1\n}\n'
CURRENT = '{\n  "a": 2\n}\n'

#: One document in the two spellings a formatter leaves a short array in.
ARRAY_EXPANDED = '{\n  "a": [\n    1,\n    2\n  ]\n}\n'
ARRAY_FOLDED = '{\n  "a": [1, 2]\n}\n'

#: How the change from COMMITTED to CURRENT reads in a diff: key ``a`` removed
#: at the committed value and added at the current one.
CHANGED = [("-", {"a": 1}), ("+", {"a": 2})]

#: The instruction a failing run has to carry, so a reader knows how to accept
#: the new surface without going looking for the command.
ACCEPT_INSTRUCTION = "scripts/gates/check_openapi.py --write"

#: The route that mounts only when the audit log is enabled.
AUDIT_ROUTE = "/api/audit"

#: A route that needs no daemon and no credentials, so it is on every build.
HEALTH_ROUTE = "/api/health"

#: The one route of the probe app.
PROBE_ROUTE = "/probe"

#: The variable that enables the audit log, and the two that carry the daemon credentials.
AUDIT_ENV = "HQPTUNER_DEBUG_LOG"
CREDENTIAL_ENVS = ("HQPTUNER_HQP_USERNAME", "HQPTUNER_HQP_PASSWORD")


def changed_entries(diff: list[str]) -> list[tuple[str, dict[str, object]]]:
    """Each removed or added body line of a unified diff as its sign and the JSON entry it carries.

    Headers are skipped, and the entry is parsed rather than matched as text, so
    neither the header labels nor the indent width decide the reading.
    """
    body = [line for line in diff if line.startswith(("+", "-")) and not line.startswith(("+++", "---"))]
    return [(line[0], json.loads("{" + line[1:].strip().rstrip(",") + "}")) for line in body]


# --- render --------------------------------------------------------------------


def test_render_ignores_the_insertion_order_of_the_mapping_it_is_handed() -> None:
    """Two equal mappings built in different orders are one snapshot, not two."""
    assert GATE.render(UNSORTED) == GATE.render(UNSORTED_OTHER_ORDER)


# --- compare -------------------------------------------------------------------


@pytest.mark.parametrize(
    ("committed", "current", "differs"),
    [(COMMITTED, COMMITTED, False), (ARRAY_EXPANDED, ARRAY_FOLDED, False), (COMMITTED, CURRENT, True)],
    ids=["same text", "short array folded onto one line", "changed value"],
)
def test_compare_finds_a_difference_only_between_two_different_documents(
    committed: str, current: str, *, differs: bool
) -> None:
    assert (GATE.compare(committed, current) != []) is differs


def test_compare_shows_a_changed_key_as_one_removed_and_one_added_line_carrying_its_values() -> None:
    assert changed_entries(GATE.compare(COMMITTED, CURRENT)) == CHANGED


# --- check: the exit code ------------------------------------------------------


def missing(_snapshot: Path) -> None:
    """Leave ``snapshot`` unwritten, as a checkout that never committed one."""


def matching(snapshot: Path) -> None:
    """Lay ``snapshot`` down holding the current text."""
    snapshot.write_text(CURRENT, encoding="utf-8")


def differing(snapshot: Path) -> None:
    """Lay ``snapshot`` down holding a text the current one differs from."""
    snapshot.write_text(COMMITTED, encoding="utf-8")


@pytest.mark.parametrize(
    ("prepare", "write", "code"),
    [
        (missing, True, 0),
        (missing, False, 1),
        (matching, False, 0),
        (matching, True, 0),
        (differing, False, 1),
        (differing, True, 0),
    ],
    ids=[
        "missing, written",
        "missing, not written",
        "matching, not written",
        "matching, written",
        "differing, not written",
        "differing, written",
    ],
)
def test_check_fails_only_a_missing_or_differing_snapshot_it_was_not_told_to_write(
    tmp_path: Path, prepare: Callable[[Path], None], code: int, *, write: bool
) -> None:
    snapshot = tmp_path / "openapi.json"
    prepare(snapshot)
    assert GATE.check(snapshot, CURRENT, write=write) == code


# --- check: the comparing half -------------------------------------------------


def test_a_passing_run_does_not_tell_anyone_to_regenerate(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    snapshot = tmp_path / "openapi.json"
    snapshot.write_text(CURRENT, encoding="utf-8")
    GATE.check(snapshot, CURRENT)
    assert ACCEPT_INSTRUCTION not in capsys.readouterr().out


def test_a_differing_snapshot_prints_the_diff(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    snapshot = tmp_path / "openapi.json"
    snapshot.write_text(COMMITTED, encoding="utf-8")
    GATE.check(snapshot, CURRENT)
    assert changed_entries(capsys.readouterr().out.splitlines()) == CHANGED


def test_a_differing_snapshot_tells_the_reader_how_to_accept_the_new_surface(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    snapshot = tmp_path / "openapi.json"
    snapshot.write_text(COMMITTED, encoding="utf-8")
    GATE.check(snapshot, CURRENT)
    assert ACCEPT_INSTRUCTION in capsys.readouterr().out


def test_a_missing_snapshot_tells_the_reader_how_to_accept_the_new_surface(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    GATE.check(tmp_path / "openapi.json", CURRENT)
    assert ACCEPT_INSTRUCTION in capsys.readouterr().out


# --- check: the writing half ---------------------------------------------------


def test_writing_a_snapshot_that_does_not_exist_yet_leaves_the_current_text_on_disk(tmp_path: Path) -> None:
    snapshot = tmp_path / "openapi.json"
    GATE.check(snapshot, CURRENT, write=True)
    assert snapshot.read_text(encoding="utf-8") == CURRENT


def test_writing_over_a_differing_snapshot_leaves_exactly_the_current_text(tmp_path: Path) -> None:
    """Accepting a new surface replaces the old one whole, with nothing appended."""
    snapshot = tmp_path / "openapi.json"
    snapshot.write_text(COMMITTED, encoding="utf-8")
    GATE.check(snapshot, CURRENT, write=True)
    assert snapshot.read_text(encoding="utf-8") == CURRENT


# --- main ----------------------------------------------------------------------


def stand_in_surface() -> str:
    """Hand ``main`` the current text in place of a render of the app."""
    return CURRENT


def test_the_write_flag_regenerates_the_snapshot_from_the_surface_main_renders(tmp_path: Path) -> None:
    snapshot = tmp_path / "openapi.json"
    GATE.main(["--write"], snapshot=snapshot, current=stand_in_surface)
    assert snapshot.read_text(encoding="utf-8") == CURRENT


@pytest.mark.parametrize(("prepare", "code"), [(matching, 0), (differing, 1)], ids=["regenerated", "stale"])
def test_without_the_write_flag_main_compares_the_surface_it_renders_with_the_snapshot(
    tmp_path: Path, prepare: Callable[[Path], None], code: int
) -> None:
    snapshot = tmp_path / "openapi.json"
    prepare(snapshot)
    assert GATE.main([], snapshot=snapshot, current=stand_in_surface) == code


# --- the surface of an app -----------------------------------------------------


def probe_app() -> FastAPI:
    """An app serving one route, so its surface is small and wholly the fixture's."""
    app = FastAPI()

    @app.get(PROBE_ROUTE)
    def probe() -> dict[str, int]:
        return {}

    return app


def test_the_surface_of_an_app_carries_the_routes_it_serves() -> None:
    assert list(json.loads(GATE.surface_of(probe_app()))["paths"]) == [PROBE_ROUTE]


def test_the_surface_of_an_app_is_already_in_the_stable_rendering() -> None:
    """Re-rendering the parsed document changes nothing, so the file on disk is canonical."""
    surface = GATE.surface_of(probe_app())
    assert GATE.render(json.loads(surface)) == surface


# --- the app the gate builds ---------------------------------------------------


def gate_status(route: str) -> int:
    """The status the app the gate builds answers a GET of ``route`` with, in the environment as it stands."""
    status: int = bare_client(GATE.surface_config()).get(route).status_code
    return status


@pytest.mark.parametrize("audit_log", [None, "audit.jsonl"], ids=["audit log disabled", "audit log enabled"])
def test_the_gates_app_serves_the_audit_route_whatever_the_environment_says_about_the_audit_log(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, audit_log: str | None
) -> None:
    """The audit router mounts on ``debug_log``; the snapshot must not care."""
    if audit_log is None:
        monkeypatch.delenv(AUDIT_ENV, raising=False)
    else:
        monkeypatch.setenv(AUDIT_ENV, str(tmp_path / audit_log))
    assert gate_status(AUDIT_ROUTE) == HTTPStatus.OK


def test_the_gates_app_builds_with_no_hqplayerd_credentials_in_the_environment(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A credential-free build still serves the routes that need no daemon."""
    for name in CREDENTIAL_ENVS:
        monkeypatch.delenv(name, raising=False)
    assert gate_status(HEALTH_ROUTE) == HTTPStatus.OK
