"""Fixture plugin (registered from conftest.py): `TestClient`s over the REST
app under test — daemonless, control-lane-only on the threaded fake, and http-
lane on the fake 8088 daemon — and a manager on an in-loop fake control daemon
whose command hooks a case arms. The description store file builders the store and route suites share sit here too."""

import asyncio
import contextlib
import functools
import json
from collections.abc import AsyncIterator, Awaitable, Callable, Iterator
from pathlib import Path
from typing import Any

import fake_http
import pytest
from apps import app_under_test, connection_stands, live_app, settled, wait_for_api
from apps import closed_port as build_closed_port
from conftest import spawn_threaded_daemon
from fake_control import DEFAULTS, CommandHooks, serve_shared
from fastapi.testclient import TestClient
from virtual_clock import VirtualClock

from hqptuner.conf.httpconf import HttpConfigClient
from hqptuner.config import Config
from hqptuner.core.manager import ConnectionManager

#: The daemon credential ``app`` builds with — distinctive enough that finding it
#: anywhere in a log is unambiguous.
CREDENTIAL = "s3cr3t-hqp-passphrase"


def app(daemon: dict[str, Any], tmp_path: Path, port: int, debug_log: Path | None) -> Iterator[TestClient]:
    """The REST surface on the fake 8088 daemon (the `http_client` shape), with
    the audit log pointed wherever the case wants it — or disabled."""
    cfg = Config(
        hqp_host="127.0.0.1",
        hqp_control_port=port,
        hqp_http_port=daemon["_port"],
        hqp_username="u",
        hqp_password=CREDENTIAL,
        alarm_threshold=1.0,
        backup_dir=tmp_path,
        preset_dir=tmp_path / "presets",
        # state-file stores in tmp — the preset saves and loads below write
        # auto-pilot and live-snapshot state, whose defaults are the dev
        # container's bind-mounted state/
        live_preset_file=tmp_path / "live-presets.json",
        # ADVISOR_ENABLED is off in every build; the suite keeps it on so the
        # switch, its background loop and the state they carry stay exercised
        advisor_enabled=True,
        favorites_file=tmp_path / "favorites.json",
        narrowing_file=tmp_path / "narrowing.json",
        description_file=tmp_path / "descriptions.json",
        matrix_mode_file=tmp_path / "matrixmodes.json",
        autopilot_file=tmp_path / "autopilot.json",
        hqp_home="/x/home",
        debug_log=debug_log,
    )
    with TestClient(app_under_test(cfg)) as client:
        yield client


def app_on_daemon(
    stack: contextlib.ExitStack, http_daemon: dict[str, Any], tmp_path: Path, ports: Iterator[int], debug_log: Path
) -> TestClient:
    """`app` with its control lane on the threaded daemon whose port ``ports`` yields, handed over once it stands.
    Both fakes close with ``stack``, the app first."""
    port = next(ports)
    stack.callback(next, ports, None)
    clients = app(http_daemon, tmp_path, port, debug_log)
    client = next(clients)
    stack.callback(next, clients, None)
    wait_for_api(client, connection_stands)
    return client


def http_app(stack: contextlib.ExitStack, root: Path, **overrides: object) -> tuple[TestClient, dict[str, Any]]:
    """`app` on an 8088 daemon of its own, whose state carries ``overrides``, with the control lane at a closed port
    and no audit log; the client and the daemon's live state. Both close with ``stack``, the app first."""
    serving = fake_http.spawn(fake_http.state(**overrides))
    daemon = next(serving)
    stack.callback(next, serving, None)
    clients = app(daemon, root, build_closed_port(), None)
    client = next(clients)
    stack.callback(next, clients, None)
    return client, daemon


#: A stamp left by an earlier write, far enough in the past that no write made during a test run can land on it.
ANCIENT = "2000-01-01T00:00:00+00:00"


def seed_descriptions(tmp_path: Path, content: str) -> Path:
    """Write ``content`` as the description store file under ``tmp_path`` and return its path."""
    path = tmp_path / "descriptions.json"
    path.write_text(content)
    return path


def stamped_descriptions(profiles: dict[str, dict[str, str]]) -> bytes:
    """A store file as another HQPTuner would have left it."""
    return json.dumps({"schema": 1, "profiles": profiles}).encode()


def description_entry(text: str, updated: str = ANCIENT) -> dict[str, str]:
    """One profile's description as the store file holds it."""
    return {"text": text, "updated": updated}


#: A manager connected to a fake daemon whose command hooks the case arms, that daemon's State, and its hooks.
HookedBuilt = tuple[ConnectionManager, dict[str, str], CommandHooks]


@pytest.fixture
async def hooked_manager(clock: VirtualClock) -> AsyncIterator[Callable[..., Awaitable[HookedBuilt]]]:
    """Build managers on in-loop fake daemons with command hooks, each connected and idle on the clock.

    Keyword arguments are the daemon's State overrides: ``state="2"`` starts the engine playing."""
    started: list[tuple[ConnectionManager, asyncio.Task[None], asyncio.Server]] = []

    async def build(**overrides: str) -> HookedBuilt:
        state = {**DEFAULTS, **overrides}
        hooks: CommandHooks = {}
        server = await asyncio.start_server(functools.partial(serve_shared, state=state, hooks=hooks), "127.0.0.1", 0)
        port = int(server.sockets[0].getsockname()[1])
        manager = ConnectionManager(Config(hqp_host="127.0.0.1", hqp_control_port=port), clock=clock)
        started.append((manager, clock.spawn(manager.run()), server))
        await settled(clock)
        return manager, state, hooks

    yield build
    for manager, task, server in started:
        manager.stop()
        await task
        await manager.aclose()
        server.close()
        await server.wait_closed()


@pytest.fixture
def daemonless_api(closed_port: int) -> Iterator[Callable[..., TestClient]]:
    """Build REST surfaces over state files a case points at, with nothing behind them.

    Every client is built with no credentials and a control lane pointed at `closed_port`, a port nothing
    listens on: nothing here can reach hqplayerd, so a route that answers at all answered without it.
    A factory rather than a plain client so a case can hand-write a file another HQPTuner version stamped
    and then open the app over it. Keyword arguments are the state files to point `Config` at (``favorites_file=...``);
    ``clock`` is the app's clock, a fresh `VirtualClock` if none."""
    clients: list[TestClient] = []

    def build(clock: VirtualClock | None = None, **files: Path) -> TestClient:
        cfg = Config(hqp_host="127.0.0.1", hqp_control_port=closed_port, hqp_username="", hqp_password="")
        for field, path in files.items():
            setattr(cfg, field, path)
        client = TestClient(app_under_test(cfg, clock))
        clients.append(client)
        client.__enter__()
        return client

    yield build
    for client in clients:
        client.__exit__(None, None, None)


@pytest.fixture
async def dead_lane_manager(closed_port: int, tmp_path: Path) -> AsyncIterator[ConnectionManager]:
    """A manager whose 8088 lane points at a port nothing serves."""
    http = HttpConfigClient("127.0.0.1", closed_port, "u", "p")
    manager = ConnectionManager(
        Config(alarm_threshold=1.0, backup_dir=tmp_path, preset_dir=tmp_path / "presets"), http, VirtualClock()
    )
    yield manager
    await manager.aclose()
    await http.aclose()


@pytest.fixture
def audit_log(tmp_path: Path) -> Path:
    """Where the app under test writes its audit log."""
    return tmp_path / "audit.jsonl"


@pytest.fixture
def audit_client(
    http_daemon: dict[str, Any], tmp_path: Path, closed_port: int, audit_log: Path
) -> Iterator[TestClient]:
    """The REST surface on the fake 8088 daemon with the audit log enabled."""
    yield from app(http_daemon, tmp_path, closed_port, audit_log)


@pytest.fixture
def unlogged_client(http_daemon: dict[str, Any], tmp_path: Path, closed_port: int) -> Iterator[TestClient]:
    """The same app with the audit log unset: the disabled case."""
    yield from app(http_daemon, tmp_path, closed_port, None)


@pytest.fixture
def live_api(threaded_daemon_port: int, tmp_path: Path) -> Iterator[TestClient]:
    yield from live_app(threaded_daemon_port, tmp_path)


@pytest.fixture
def chain_api(tmp_path: Path) -> Iterator[Callable[..., TestClient]]:
    """Build the control-only app on a fake daemon carrying the given State and
    Status overrides. A factory rather than a fixture per case: which chain the
    engine has loaded is four different daemon situations, and a fixture pair for
    each would be six near-identical fixtures for four one-line tests.

    Every client built here shares one preset store (``tmp_path``), which is what
    lets a preset saved against one engine situation be applied against another."""
    daemons: list[Iterator[int]] = []
    apps: list[Iterator[TestClient]] = []

    def build(**overrides: str) -> TestClient:
        daemon = spawn_threaded_daemon(overrides)
        daemons.append(daemon)
        app = live_app(next(daemon), tmp_path)
        apps.append(app)
        return next(app)

    yield build
    for app in apps:
        next(app, None)
    for daemon in daemons:
        next(daemon, None)


@pytest.fixture
def api_client() -> Iterator[TestClient]:
    """The REST surface with no daemon behind it (control lane at a closed port,
    no credentials) — for the routes whose behavior is guards and buffering
    rather than daemon traffic."""
    cfg = Config(hqp_host="127.0.0.1", hqp_control_port=build_closed_port())
    with TestClient(app_under_test(cfg)) as test_client:
        yield test_client


@pytest.fixture
def http_client(http_daemon: dict[str, Any], tmp_path: Path, closed_port: int) -> Iterator[TestClient]:
    """The REST surface with its http lane wired to the faithful fake 8088
    daemon; control lane at a closed port (http-only operations never touch it).
    Small alarm so a rejected apply times out fast; backups, presets, and parked
    filters land in tmp, never in the repo; `hqp_home` is pinned so filter-upload
    path assertions read verbatim."""
    cfg = Config(
        hqp_host="127.0.0.1",
        hqp_control_port=closed_port,
        hqp_http_port=http_daemon["_port"],
        hqp_username="u",
        hqp_password="p",
        alarm_threshold=1.0,
        backup_dir=tmp_path,
        preset_dir=tmp_path / "presets",
        # every state-file store in tmp too — a preset save through this client
        # records auto-pilot state, and the defaults are the dev container's
        # bind-mounted state/ (the conftest env guard backstops this)
        live_preset_file=tmp_path / "live-presets.json",
        # ADVISOR_ENABLED is off in every build; the suite keeps it on so the
        # switch, its background loop and the state they carry stay exercised
        advisor_enabled=True,
        favorites_file=tmp_path / "favorites.json",
        narrowing_file=tmp_path / "narrowing.json",
        description_file=tmp_path / "descriptions.json",
        matrix_mode_file=tmp_path / "matrixmodes.json",
        autopilot_file=tmp_path / "autopilot.json",
        hqp_home="/x/home",
    )
    with TestClient(app_under_test(cfg)) as test_client:
        yield test_client
