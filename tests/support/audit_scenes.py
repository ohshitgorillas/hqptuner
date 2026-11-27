"""Fixture plugin (registered from conftest.py): audit-log scenes, each driven once per process and shared.

A case about what the audit log says after a write needs the app standing on both fakes and the write made, which
costs more calls than a test may make, and the cases that read the same write's log read the same evidence. ``scenes``
drives a scene once, on an app of its own that is closed before the evidence is handed back, and every case that asks
for that scene gets the same evidence: what was read off the log, never the app. The evidence is plain data nothing can
change, so a case's answer does not depend on which case asked first, and an app is never left standing between cases.

``control_rig`` is the other way to share: one app on the control lane that stays standing for the process, which a
case writes on and which is put back to its start when the case is done. A scene driven on it is shared as above; a
write only one test needs is made by that test on it, and what it costs is that test's.

It is a session fixture, here rather than in a test module, so a test file collected twice in one pytest process
drives each scene once and builds the rig once.
"""

import contextlib
from collections.abc import AsyncIterator, Callable, Hashable, Iterator
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any, Self

import fake_http
import pytest
from apps import (
    advance_app,
    app_manager,
    app_under_test,
    closed_port,
    connection_stands,
    two_lane_config,
    wait_for_api,
)
from conftest import spawn_threaded_daemon
from fake_control import DEFAULTS, CommandHooks, CommandLog
from fastapi.testclient import TestClient
from fixtures_clients import app, app_on_daemon
from fixtures_daemons import handshakes
from narrow import FixtureError
from virtual_clock import VirtualClock

from hqptuner.conf.httpconf import HttpConfigClient
from hqptuner.config import Config
from hqptuner.core.manager import ConnectionManager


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


@contextlib.asynccontextmanager
async def preset_lane_manager(root: Path, **config: object) -> AsyncIterator[ConnectionManager]:
    """A manager that is never run, holding an 8088 client on a fake daemon of its own, for a case that drives the
    preset lane on it: backups and presets under ``root``, the audit log at ``root / "audit.jsonl"``, and ``config``
    replacing Config fields. The manager, its client and the fake are closed on exit."""
    serving = fake_http.spawn(fake_http.state())
    http_daemon = next(serving)
    http = HttpConfigClient("127.0.0.1", http_daemon["_port"], "u", "p")
    defaults: dict[str, Any] = {
        "alarm_threshold": 1.0,
        "backup_dir": root,
        "preset_dir": root / "presets",
        "debug_log": root / "audit.jsonl",
    }
    cfg = Config(**{**defaults, **config})
    manager = ConnectionManager(cfg, http, VirtualClock())
    try:
        yield manager
    finally:
        await manager.aclose()
        await http.aclose()
        next(serving, None)


@dataclass(frozen=True)
class ControlRig:
    """One app on a threaded fake 4321 daemon and a fake 8088 daemon, with credentials, standing for the whole process.

    A case that writes on it does so inside ``used``, and the rig is put back to its start before the next case:
    the daemon's State is the defaults again and its hooks are gone, the staged buffer is empty, the audit log
    and the daemon's command log hold nothing, and the app holds a standing connection whose readings are the
    defaults'. A connection a case dropped is dialed again, the cost of which is that case's own."""

    client: TestClient
    audit_log: Path
    engine: dict[str, str]
    log: CommandLog
    hooks: CommandHooks

    @contextlib.contextmanager
    def used(self) -> Iterator[Self]:
        """The rig for one case, put back to its start when the case is done, however it ended."""
        try:
            yield self
        finally:
            self._put_back()

    def _put_back(self) -> None:
        dropped = bool(self.engine["_close"])
        handshaken = handshakes(self.log)
        self.hooks.clear()
        self.client.delete("/api/config/pending")
        for name in self.engine.keys() - DEFAULTS.keys():
            del self.engine[name]
        self.engine.update(DEFAULTS)
        interval = app_manager(self.client).cfg.poll_interval
        # a poll reads the defaults into the readings; a dropped connection is dialed again by the manager
        # on its own clock, which reads them as it connects
        for _ in range(REDIAL_POLLS if dropped else 1):
            advance_app(self.client, interval)
            if not dropped or handshakes(self.log) > handshaken:
                break
        else:
            raise FixtureError(reason="the app never dialed the daemon again after its connection was dropped")
        self.log.clear()
        self.audit_log.write_text("", encoding="utf-8")


#: The most poll passes a dropped connection is given to be dialed again, a bound that turns a manager that never
#: redials into a loud failure.
REDIAL_POLLS = 20


@pytest.fixture(scope="session")
def control_rig(tmp_path_factory: pytest.TempPathFactory) -> Iterator[ControlRig]:
    """The rig of the process, built when a case first asks for it and closed at the end of the session."""
    root = tmp_path_factory.mktemp("control-rig")
    engine = dict(DEFAULTS)
    log: CommandLog = []
    hooks: CommandHooks = {}
    audit_log = root / "audit.jsonl"
    with contextlib.ExitStack() as stack:
        ports = spawn_threaded_daemon(state=engine, log=log, hooks=hooks)
        port = next(ports)
        stack.callback(next, ports, None)
        serving = fake_http.spawn(fake_http.state())
        http = next(serving)
        stack.callback(next, serving, None)
        client = stack.enter_context(
            TestClient(app_under_test(replace(two_lane_config(http, port, root), debug_log=audit_log)))
        )
        wait_for_api(client, connection_stands)
        log.clear()
        yield ControlRig(client, audit_log, engine, log, hooks)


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
