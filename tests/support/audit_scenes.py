"""Fixture plugin (registered from conftest.py): audit-log scenes, each driven once per process and shared.

A case about what the audit log says after a write needs the app standing on both fakes and the write made, which
costs more calls than a test may make, and the cases that read the same write's log read the same evidence. ``scenes``
drives a scene once, on an app of its own that is closed before the evidence is handed back, and every case that asks
for that scene gets the same evidence: what was read off the log, never the app. The evidence is plain data nothing can
change, so a case's answer does not depend on which case asked first, and an app is never left standing between cases.

It is a session fixture, here rather than in a test module, so a test file collected twice in one pytest process
drives each scene once.
"""

import contextlib
from collections.abc import Callable, Hashable, Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import fake_http
import pytest
from apps import closed_port
from fastapi.testclient import TestClient
from fixtures_clients import app, app_on_daemon
from narrow import FixtureError


@dataclass(frozen=True)
class Rig:
    """An app standing on the fakes, and what a scene reads of it."""

    client: TestClient
    audit_log: Path
    root: Path
    http: dict[str, Any]


@contextlib.contextmanager
def audit_rig(root: Path, control_ports: Iterator[int] | None = None) -> Iterator[Rig]:
    """The REST app on the fake 8088 daemon with its audit log under ``root``, everything closed on exit, the app first.

    ``control_ports`` is the threaded 4321 daemon the app's control lane dials, as ``spawn_threaded_daemon`` yields
    it; without one the control lane points at a port nothing serves, as ``audit_client`` does."""
    audit_log = root / "audit.jsonl"
    with contextlib.ExitStack() as stack:
        serving = fake_http.spawn(fake_http.state())
        http = next(serving)
        stack.callback(next, serving, None)
        if control_ports is None:
            clients = app(http, root, closed_port(), audit_log)
            client = next(clients)
            stack.callback(next, clients, None)
        else:
            client = app_on_daemon(stack, http, root, control_ports, audit_log)
        yield Rig(client, audit_log, root, http)


class Scenes:
    """Evidence by scene, each scene driven the first time it is asked for."""

    def __init__(self, roots: pytest.TempPathFactory) -> None:
        self._roots = roots
        self._made: dict[Hashable, object] = {}

    def of[V](self, key: Hashable, kind: type[V], drive: Callable[[Path], V]) -> V:
        """The evidence of the scene ``key``, driven by ``drive`` in a directory of its own on the first ask."""
        if key not in self._made:
            self._made[key] = drive(self._roots.mktemp("audit-scene"))
        evidence = self._made[key]
        if not isinstance(evidence, kind):
            raise FixtureError(reason=f"scene {key!r} holds {type(evidence).__name__}, not {kind.__name__}")
        return evidence


@pytest.fixture(scope="session")
def scenes(tmp_path_factory: pytest.TempPathFactory) -> Scenes:
    """The scenes driven so far in this process."""
    return Scenes(tmp_path_factory)
