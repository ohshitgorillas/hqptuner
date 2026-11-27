"""Fixture plugin (registered from conftest.py): the live OpenAPI surface, rendered once for the process and shared.

``scripts/gates/check_openapi.py`` renders the live app's OpenAPI document, and one render costs the pydantic schema
generation of every route, which is more calls than a test may make. Every case of ``test_openapi_snapshot.py`` that is
about the live surface reads one of the renders below instead of making its own. They are session fixtures, here
rather than in the test module, so a test file collected twice in one pytest process builds each of them once.
"""

from collections.abc import Iterator
from pathlib import Path
from types import ModuleType

import pytest
from gate_scripts import load_gate

#: The repository root: this file is ``tests/support/openapi_surface.py``.
REPO_ROOT = Path(__file__).resolve().parents[2]

#: The variable that enables the audit log, and the two that carry the daemon credentials.
AUDIT_ENV = "HQPTUNER_DEBUG_LOG"
CREDENTIAL_ENVS = ("HQPTUNER_HQP_USERNAME", "HQPTUNER_HQP_PASSWORD")

#: A snapshot text the live surface differs from.
STALE_SNAPSHOT = "{}\n"


@pytest.fixture(scope="session")
def openapi_gate() -> ModuleType:
    """The OpenAPI snapshot gate, imported by path."""
    return load_gate(REPO_ROOT / "scripts" / "gates" / "check_openapi.py", "check_openapi_shared")


@pytest.fixture(scope="session")
def openapi_surface(openapi_gate: ModuleType) -> Iterator[str]:
    """The live surface as ``current_spec`` renders it with no audit log and no credentials in the environment."""
    with pytest.MonkeyPatch.context() as mp:
        for name in (AUDIT_ENV, *CREDENTIAL_ENVS):
            mp.delenv(name, raising=False)
        yield openapi_gate.current_spec()


@pytest.fixture(scope="session")
def openapi_surface_with_audit_log(openapi_gate: ModuleType, tmp_path_factory: pytest.TempPathFactory) -> Iterator[str]:
    """The live surface as ``current_spec`` renders it with the audit log enabled in the environment."""
    with pytest.MonkeyPatch.context() as mp:
        mp.setenv(AUDIT_ENV, str(tmp_path_factory.mktemp("openapi-audit") / "audit.jsonl"))
        yield openapi_gate.current_spec()


@pytest.fixture(scope="session")
def openapi_written_snapshot(openapi_gate: ModuleType, tmp_path_factory: pytest.TempPathFactory) -> Path:
    """The snapshot ``main`` leaves when handed ``--write``."""
    snapshot = tmp_path_factory.mktemp("openapi-written") / "openapi.json"
    openapi_gate.main(["--write"], snapshot=snapshot)
    return snapshot


@pytest.fixture(scope="session")
def openapi_compared_exit_codes(
    openapi_gate: ModuleType, openapi_written_snapshot: Path, tmp_path_factory: pytest.TempPathFactory
) -> dict[str, int]:
    """What ``main`` returns comparing the live surface against a regenerated snapshot and against a stale one."""
    stale = tmp_path_factory.mktemp("openapi-stale") / "openapi.json"
    stale.write_text(STALE_SNAPSHOT, encoding="utf-8")
    return {
        "regenerated": openapi_gate.main([], snapshot=openapi_written_snapshot),
        "stale": openapi_gate.main([], snapshot=stale),
    }
