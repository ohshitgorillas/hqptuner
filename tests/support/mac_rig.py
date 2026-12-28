"""Fixture plugin (registered from conftest.py): a manager on a Mac daemon, which is a control fake reporting platform
Mac, the 8088 fake of ``fake_mac_http``, and a config directory of the test's own holding ``hqplayerd.xml``; beside it
the config files several cases start that daemon on or have it write."""

import contextlib
from collections.abc import Awaitable, Callable, Iterator, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from types import MappingProxyType

import pytest
from conftest import DaemonFactory, StartManager, minimal_wave
from fake_mac_http import BEFORE_XML, CONFIG_PAGE, MATRIX_PAGE, Left, MacDaemon, Pages, serve
from virtual_clock import VirtualClock

from hqptuner.core.manager import ConnectionManager


@dataclass(frozen=True)
class MacRig:
    """A connected manager and the Mac daemon it writes to."""

    manager: ConnectionManager
    daemon: MacDaemon
    #: Start another manager on the same daemon and the same state directories, as a restarted HQPTuner.
    restart: Callable[[], Awaitable[ConnectionManager]]
    audit_log: Path


@dataclass(frozen=True)
class MatrixSide:
    """The matrix half of a rig's daemon: its ``/matrix`` page, that page after a ``/config`` post, what each post to a
    matrix route leaves behind, and the State its control fake reports."""

    page: Pages = MATRIX_PAGE
    page_after_config: Pages | None = None
    leaves: Sequence[Left] = (Left(),)
    control: Mapping[str, str] = MappingProxyType({})
    #: Whether the manager keeps the State it read, so an apply carries what was changed live.
    keeps_live: bool = False
    #: How long the manager waits for the daemon, in seconds of the virtual clock.
    window: float = 6.0


#: Start a rig: ``writes`` are the files its ``/config`` posts leave behind in order, ``before`` the file the daemon
#: runs on (None for a directory without one), ``page`` its ``/config`` page, ``page_after`` that page after a
#: ``/config`` post, ``profile_pages`` that page after each post to a profile route, and ``matrix`` its matrix half.
StartMac = Callable[..., Awaitable[MacRig]]


_AS_CAPTURED = MatrixSide(window=15.0)

#: The upload a test parks where its bytes matter.
ROOM = minimal_wave(48)


def saved(xml: bytes, **attrs: str) -> bytes:
    """``xml`` with each ``attr`` rewritten on its first occurrence, as a file the daemon saved."""
    for attr, value in attrs.items():
        head, found, tail = xml.partition(f' {attr}="'.encode())
        if not found:
            raise KeyError(attr)
        xml = head + found + value.encode() + b'"' + tail.partition(b'"')[2]
    return xml


#: The captured config with the rate family every config write pins.
PINNED = saved(BEFORE_XML, auto_family="1")
#: ``PINNED`` with ``quick_pause`` on, as a ``/config`` post leaves it.
QUICK_PAUSED = saved(PINNED, quick_pause="1")
#: The captured config apart in one engine attribute, and in one setting.
THREADED = saved(BEFORE_XML, multicore="1")
WIDE_FFT = saved(BEFORE_XML, fft_size="4096")


def with_fixed_volume(level: str, xml: bytes = BEFORE_XML) -> bytes:
    """``xml`` with fixed volume on at ``level``, in place of the captured element that is commented out."""
    return xml.replace(b'<!--<fixed volume="-3"/>-->', f'<fixed volume="{level}"/>'.encode())


def parked(manager: ConnectionManager, name: str = "room.wav", data: bytes = ROOM) -> str:
    """Upload a filter, and return the path the browser puts in a row for it."""
    return manager.presetops.park_filter(name, data)["path"]


async def rewrite_late(mac: MacRig, xml: bytes) -> str | None:
    """Rewrite the daemon's file with ``xml`` once half of the manager's wait for it has passed, and return the preset
    that was active just before."""
    await mac.manager.clock.sleep(mac.manager.alarm_threshold / 2)
    active = mac.manager.presetops.store.active
    mac.daemon.config_file.write_bytes(xml)
    return active


def mac_daemon(
    state: Path,
    served: contextlib.ExitStack,
    writes: Sequence[bytes],
    matrix: MatrixSide,
    *,
    before: bytes | None = BEFORE_XML,
    page: str = CONFIG_PAGE,
    page_after: str | None = None,
    profile_pages: Sequence[str] = (),
    now: Callable[[], float] = lambda: 0.0,
) -> MacDaemon:
    """A Mac daemon served until ``served`` closes, its config directory under ``state``; the arguments are
    ``StartMac``'s."""
    config_file = state / "hqplayer" / "hqplayerd.xml"
    config_file.parent.mkdir()
    if before is not None:
        config_file.write_bytes(before)
    mac = MacDaemon(config_file, writes or (BEFORE_XML,), page, page_after, profile_pages, now=now)
    mac.leaves, mac.matrix_page, mac.matrix_after_config = matrix.leaves, matrix.page, matrix.page_after_config
    return serve(mac, served)


@pytest.fixture
def start_mac(
    start_manager: StartManager, daemon: DaemonFactory, tmp_path: Path, clock: VirtualClock
) -> Iterator[StartMac]:
    with contextlib.ExitStack() as served:

        async def start(
            *writes: bytes,
            before: bytes | None = BEFORE_XML,
            page: str = CONFIG_PAGE,
            page_after: str | None = None,
            profile_pages: Sequence[str] = (),
            platform: str = "Mac",
            matrix: MatrixSide = _AS_CAPTURED,
        ) -> MacRig:
            mac = mac_daemon(
                tmp_path,
                served,
                writes,
                matrix,
                before=before,
                page=page,
                page_after=page_after,
                profile_pages=profile_pages,
                now=clock.monotonic,
            )
            port, _, _ = await daemon(_platform=platform, **matrix.control)

            audit_log = tmp_path / "audit.jsonl"

            async def run() -> ConnectionManager:
                manager = await start_manager(
                    mac.port,
                    hqp_control_port=port,
                    hqp_config_dir=mac.config_file.parent,
                    alarm_threshold=matrix.window,
                    debug_log=audit_log,
                )
                if not matrix.keeps_live:
                    # nothing live is carried, so what is posted is the file and the staged edits alone
                    playing = matrix.control.get("matrix_profile")
                    manager.readings.state = None if playing is None else {"matrix_profile": playing}
                return manager

            rig = MacRig(await run(), mac, run, audit_log)
            mac.since = clock.monotonic()
            return rig

        yield start
