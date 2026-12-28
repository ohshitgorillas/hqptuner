"""Shared fixtures over the two fake daemons (docs/testing.md — fakes speak the
wire protocol, over the in-process network).

The Control API fake itself is `fake_control`; the port-8088 HTTP fake is
`fake_http`. The fixture families over them live in the plugin modules
registered below: the daemons themselves in `fixtures_daemons`, the Mac one in
`mac_rig`, the `TestClient`s over the REST app in `fixtures_clients`. What stays
here is the autouse guards, the helpers test modules import by name (`spawn_threaded_daemon`,
the type aliases) — `live_app`/`closed_port`/`wait_for_api`/`advance_app`/
`app_manager`/`settle_app`/`settled`/`advanced` (the plain functions, not the
fixture below) live in `apps` now, imported from there directly by every test
module that wants one — and the manager fixtures built on them."""

import contextlib
import functools
import gc
import itertools
import os
import socket
import struct
from collections.abc import AsyncIterator, Awaitable, Callable, Coroutine, Iterator, Mapping
from pathlib import Path
from types import MappingProxyType
from typing import TYPE_CHECKING, Any

import apps
import fake_http
import fake_network
import pytest
from apps import settled
from fake_control import CommandLog, serve, serve_shared
from fake_network import NETWORK
from narrow import FixtureError
from virtual_clock import VirtualClock

from hqptuner.conf.httpconf import HttpConfigClient
from hqptuner.config import Config
from hqptuner.core.manager import ConnectionManager

if TYPE_CHECKING:
    import asyncio

pytest_plugins = ["fixtures_daemons", "fixtures_clients", "mac_rig", "socket_guard"]

#: The one ``HQPTUNER_*`` name the shell keeps: it points at the host's own
#: chromium binary, which is a fact about the machine the browser suite runs on
#: rather than a knob the app reads. Scrubbing it would send e2e to playwright's
#: bundled browser instead.
_KEPT_ENVS = frozenset({"HQPTUNER_CHROMIUM"})


@pytest.fixture(scope="session", autouse=True)
def _no_inherited_environment() -> Iterator[dict[str, str]]:
    """No test reads a knob the shell happened to export (docs/testing.md rule
    16), and the suite still knows what that shell said.

    The suite is run from shells carrying ``HQPTUNER_*`` variables for their own
    reasons — sourced credentials, a hand-set store path, a daemon address — and
    a fixture that forgets an override then reads the developer's value instead
    of the harness's, which is a test of the machine it ran on. So every one of
    those names is dropped for the whole session before any other fixture runs,
    and the mapping is yielded to the two guards below and to the one place that
    wants the shell's own values back: the live canary, which is about the real
    daemon at the real address."""
    captured = {name: value for name, value in os.environ.items() if name.startswith("HQPTUNER_")}
    with pytest.MonkeyPatch.context() as mp:
        for name in captured.keys() - _KEPT_ENVS:
            mp.delenv(name, raising=False)
        yield captured


@pytest.fixture(scope="session", autouse=True)
def _state_never_touches_the_repo(
    _no_inherited_environment: dict[str, str], tmp_path_factory: pytest.TempPathFactory
) -> Iterator[None]:
    """Backstop: a bare ``Config()`` in any test resolves its state folder, and
    so every store in it, into a session tmp dir, never the repo's own ``state/``.

    The repo default is the dev container's bind mount, the running install's
    live state. ``HQPTUNER_STATE_DIR`` names the one folder every store lands
    in, so pointing it here moves them all. Explicit per-test ``tmp_path``
    overrides in fixtures remain the first line; this exists so the next
    omission costs nothing."""
    tmp = tmp_path_factory.mktemp("repo-path-guard")
    with pytest.MonkeyPatch.context() as mp:
        mp.setenv("HQPTUNER_STATE_DIR", str(tmp))
        yield


#: A loopback address no fake binds, so a probe of it is refused at once.
_UNSERVED_ADDRESS = "127.0.0.254"

#: The daemon ports whose defaults are the host's own hqplayerd.
_HELD_PORT_ENVS = ("HQPTUNER_HQP_CONTROL_PORT", "HQPTUNER_HQP_HTTP_PORT", "HQPTUNER_HQP_METERING_PORT")


@pytest.fixture(scope="session", autouse=True)
def _no_daemon_but_the_fakes(_no_inherited_environment: dict[str, str]) -> Iterator[None]:
    """Backstop: a ``Config`` that names no daemon port or container-host alias reaches nothing.

    The control, 8088 and metering defaults are the ports the host's own hqplayerd serves, and
    the ungated readers (``/about``, ``/log``) fetch from 8088 whether or not a credential is set.
    The alias defaults to a DNS name the start-up probe resolves. Any of these defaults makes a
    test of the machine it ran on (docs/testing.md rule 16), and the control one can write to it.
    Each port is held bound and never listened on for the whole session, so a connect to it is
    refused and no later listener can take it. Cases that want a daemon pass its port themselves.
    """
    held = {env: socket.socket() for env in _HELD_PORT_ENVS}
    with contextlib.ExitStack() as stack, pytest.MonkeyPatch.context() as mp:
        for env, sock in held.items():
            stack.enter_context(sock)
            sock.bind(("127.0.0.1", 0))
            mp.setenv(env, str(sock.getsockname()[1]))
        mp.setenv("HQPTUNER_CONTAINER_HOST_ALIAS", _UNSERVED_ADDRESS)
        yield


@pytest.fixture(scope="session", autouse=True)
def _collected_once() -> None:
    """Take the imported app and the collected tests out of the garbage collector's reach before the first test runs.

    They live as long as the session, so every full collection during the run would walk them to free nothing.
    """
    gc.collect()
    gc.freeze()


#: The number each test's directory carries, so its name is the session's own without a look at the ones before it.
_DIRECTORIES = itertools.count()


@pytest.fixture
def tmp_path(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """A directory of the test's own, in place of pytest's, which lists every earlier test's directory to name one."""
    return tmp_path_factory.mktemp(f"test-{next(_DIRECTORIES)}", numbered=False)


@pytest.fixture
def clock() -> VirtualClock:
    """The clock every manager and app under test paces on: retry, verify and
    poll loops run the same passes against the fakes, in virtual time."""
    return VirtualClock()


#: Invented metadata for the app under test: join and lookup mechanics run on
#: this, never on the shipped prose (docs/testing.md rule 9).
METADATA_MIN = Path(__file__).parent / "support" / "fixtures" / "metadata_min"

#: Bytes of a WAVE container before its samples: RIFF form header, a 16-byte
#: PCM `fmt ` chunk, and the `data` chunk header.
WAVE_HEADER_BYTES = 44


def minimal_wave(size: int = WAVE_HEADER_BYTES + 2) -> bytes:
    """A minimal PCM WAVE container, one 16-bit channel at 44100 Hz, whose
    `data` chunk is padded with null samples so the whole file is exactly
    ``size`` bytes (46 at least: the header plus one sample). The RIFF form and
    `data` sizes are kept in step with the padding, so a strict and a lax
    container check accept the same bytes."""
    data_len = size - WAVE_HEADER_BYTES
    if data_len < 2:
        raise FixtureError(reason="a WAVE container needs at least one sample")
    fmt = struct.pack("<HHIIHH", 1, 1, 44100, 88200, 2, 16)
    return b"".join(
        [
            b"RIFF",
            struct.pack("<I", 4 + 8 + len(fmt) + 8 + data_len),
            b"WAVE",
            b"fmt ",
            struct.pack("<I", len(fmt)),
            fmt,
            b"data",
            struct.pack("<I", data_len),
            bytes(data_len),
        ]
    )


DaemonFactory = Callable[..., Awaitable[tuple[int, CommandLog, dict[str, str]]]]

#: A manager already connected to a fake daemon, that daemon's recorded traffic,
#: and its live State — writing to the State is how a test says the engine moved
#: with no command sent (a source change under ``[source]`` mode).
LiveBuilt = tuple[ConnectionManager, CommandLog, dict[str, str]]
LiveManager = Callable[..., Awaitable[LiveBuilt]]

#: Each manager the builders below hand over, and the state of the fake 8088 daemon it reads: writing to that state,
#: or calling its ``_take_lane_down``, is how a case says the configuration lane changed mid-run.
HttpLanes = dict[ConnectionManager, dict[str, Any]]


@pytest.fixture
def http_lanes() -> HttpLanes:
    return {}


def serve_http_lane(served: contextlib.ExitStack, **extra: object) -> dict[str, Any]:
    """A fake 8088 daemon on the in-process network until ``served`` closes; ``extra`` overrides its state."""
    return served.enter_context(contextlib.contextmanager(fake_http.spawn)(fake_http.state(**extra), in_process=True))


def ready_or_raise(manager: ConnectionManager) -> ConnectionManager:
    """``manager``, which a builder hands over only once both lanes stand; a builder that cannot get there raises."""
    if not manager.ready:
        raise FixtureError(
            reason=f"the manager is not ready: connected={manager.connected.is_set()}, "
            f"http_ok={manager.readings.http_ok}, config_error={manager.readings.config_error!r}"
        )
    return manager


class Runs:
    """The managers a builder has set running on the clock, each with the 8088 client it reads through."""

    def __init__(self, clock: VirtualClock) -> None:
        self._clock = clock
        self._started: list[tuple[ConnectionManager, asyncio.Task[None], HttpConfigClient]] = []

    async def start(self, cfg: Config, http: HttpConfigClient) -> ConnectionManager:
        """Run a manager for ``cfg`` over ``http``; handed over ready, idle on the clock."""
        manager = ConnectionManager(cfg, http, self._clock, NETWORK)
        self._started.append((manager, self._clock.spawn(manager.run()), http))
        await settled(self._clock)
        return ready_or_raise(manager)

    async def close(self) -> None:
        for manager, task, http in self._started:
            manager.stop()
            await task
            await manager.aclose()
            await http.aclose()


def http_client_of(port: int) -> HttpConfigClient:
    """An 8088 client for the fake daemon at ``port`` on the in-process network."""
    return HttpConfigClient("127.0.0.1", port, "u", "p", NETWORK.http_options("127.0.0.1", port))


@pytest.fixture
async def live_manager(
    daemon: DaemonFactory, clock: VirtualClock, tmp_path: Path, http_lanes: HttpLanes
) -> AsyncIterator[LiveManager]:
    """Build managers on fake daemons, each connected on both lanes and idle on the
    clock when handed over, stopping each at teardown.

    Every manager reads its own fake 8088 daemon (``http_lanes`` holds its state), so
    ``ready`` is true on handover or the builder raises. Keyword arguments are the
    4321 daemon's State overrides (``config`` is the one exception: a mapping of
    ``Config`` fields for the manager) — ``rate="2"`` starts the engine already pinned,
    ``mode="2"`` starts it with the SDM chain loaded, ``_deaf="SetMode"`` starts one
    whose ``SetMode`` answers OK without applying (protocol.md §4: OK is not proof).
    A case that waits on the manager's own poll loop advances the clock by a
    ``poll_interval``.
    """
    runs = Runs(clock)
    with contextlib.ExitStack() as served:

        async def build(*, config: Mapping[str, object] = MappingProxyType({}), **overrides: str) -> LiveBuilt:
            port, log, state = await daemon(**overrides)
            http_state = serve_http_lane(served)
            defaults: dict[str, Any] = {
                "hqp_host": "127.0.0.1",
                "hqp_control_port": port,
                "hqp_http_port": http_state["_port"],
                "backup_dir": tmp_path / "backups",
                "preset_dir": tmp_path / "presets",
            }
            cfg = Config(**{**defaults, **config})
            manager = await runs.start(cfg, http_client_of(http_state["_port"]))
            http_lanes[manager] = http_state
            return manager, log, state

        yield build
        await runs.close()


# --- a manager running BOTH lanes, 4321 and 8088 ----------------------------

#: Start a manager against the 4321 fake plus an 8088 lane on the given port;
#: keyword arguments override its Config.
StartManager = Callable[..., Coroutine[Any, Any, ConnectionManager]]


@pytest.fixture
async def start_manager(live_daemon_port: int, tmp_path: Path, clock: VirtualClock) -> AsyncIterator[StartManager]:
    """Run a manager against the 4321 fake plus an 8088 lane at ``http_port``,
    handed over once its first connect has run and it idles on the clock;
    everything is torn down at exit."""
    runs = Runs(clock)

    async def start(http_port: int, **overrides: object) -> ConnectionManager:
        defaults: dict[str, Any] = {
            "hqp_host": "127.0.0.1",
            "hqp_control_port": live_daemon_port,
            "hqp_http_port": http_port,
            "backup_dir": tmp_path / "backups",
            "preset_dir": tmp_path / "presets",
        }
        return await runs.start(Config(**{**defaults, **overrides}), http_client_of(http_port))

    yield start
    await runs.close()


# --- the same control-daemon fake, registered for a sync test --------------
# `TestClient` runs the app (and its ConnectionManager) inside its own thread's
# event loop, where the in-loop fakes above are unreachable from a sync test
# body. `spawn_threaded_daemon` registers the identical `serve` protocol on the
# in-process network at a port number of its own; the fake answers on whichever
# loop dials it, so it needs no thread and no listener.


def spawn_threaded_daemon(
    overrides: Mapping[str, str] = MappingProxyType({}),
    state: dict[str, str] | None = None,
    log: CommandLog | None = None,
    host: str = "127.0.0.1",
    bind_port: int = 0,
) -> Iterator[int]:
    # `state` shares ONE dict across connections, as the `daemon` fixture does —
    # how a sync test moves a daemon the app has already connected to; `log`
    # likewise, so a sync test can watch the daemon's side of the wire.
    # `host`/`bind_port` put daemons at two loopback ADDRESSES on one port number,
    # which is what a test of which address the app dials needs; the defaults
    # keep every existing caller on a port the network draws at 127.0.0.1.
    handler = (
        functools.partial(serve, overrides=overrides, log=log)
        if state is None
        else functools.partial(serve_shared, state=state, log=log)
    )
    with fake_network.serving(handler, host, bind_port) as port:
        yield port


# --- a manager wired to the fake HTTP config daemon -------------------------

ManagerFactory = Callable[..., Awaitable[ConnectionManager]]


@pytest.fixture
async def http_manager_factory(tmp_path: Path, clock: VirtualClock) -> AsyncIterator[ManagerFactory]:
    """Build managers on a fake 4321 daemon of their own and a fake 8088 daemon, each
    running on the clock and handed over ready, closing every client at teardown.

    The 8088 daemon is an argument because the outage suites want the
    ``dying``/``stale`` variants; keyword arguments override the Config for the
    suites that need a different one (a longer ``alarm_threshold`` for the
    stale-readback case, ``hqp_home`` for the filter-upload path assertions).

    ``alarm_threshold`` defaults to 1.0 so a rejected apply gives up after a
    couple of virtual polls rather than the production 15 s window; the backup
    and preset directories land in ``tmp_path``, never in the repo.
    """
    runs = Runs(clock)
    with contextlib.ExitStack() as served:

        async def build(http_daemon: dict[str, Any], **overrides: object) -> ConnectionManager:
            defaults: dict[str, Any] = {
                "hqp_host": "127.0.0.1",
                "hqp_control_port": served.enter_context(fake_network.serving(serve)),
                "hqp_http_port": http_daemon["_port"],
                "alarm_threshold": 1.0,
                "backup_dir": tmp_path,
                "preset_dir": tmp_path / "presets",
            }
            return await runs.start(Config(**{**defaults, **overrides}), http_client_of(http_daemon["_port"]))

        yield build
        await runs.close()


@pytest.fixture
async def http_manager(http_manager_factory: ManagerFactory, http_daemon: dict[str, Any]) -> ConnectionManager:
    """The common case: one manager on the healthy fake daemon."""
    return await http_manager_factory(http_daemon)


@pytest.fixture
async def clamping_manager(
    http_manager_factory: ManagerFactory, clamping_http_daemon: dict[str, Any]
) -> ConnectionManager:
    """A manager whose daemon rewrites a setting the user never staged."""
    return await http_manager_factory(clamping_http_daemon)


# --- ports and guards for the REST app under test ---------------------------


@pytest.fixture(scope="session", autouse=True)
def _app_shells() -> Iterator[None]:
    """Stop the app shells the session's apps ran on once it is done (``apps.ready_app``)."""
    yield
    apps.close_shells()


@pytest.fixture
def closed_port() -> int:
    return apps.closed_port()
