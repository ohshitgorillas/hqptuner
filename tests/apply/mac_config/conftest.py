"""A manager on a Mac daemon: a control fake reporting platform Mac, the 8088 fake of ``fake_mac_http``, and a
config directory of the test's own holding ``hqplayerd.xml``."""

import contextlib
from collections.abc import Awaitable, Callable, Iterator, Sequence
from dataclasses import dataclass
from pathlib import Path

import pytest
from conftest import DaemonFactory, StartManager
from fake_mac_http import BEFORE_XML, CONFIG_PAGE, MacDaemon, serve

from hqptuner.core.manager import ConnectionManager


@dataclass(frozen=True)
class MacRig:
    """A connected manager and the Mac daemon it writes to."""

    manager: ConnectionManager
    daemon: MacDaemon
    #: Start another manager on the same daemon and the same state directories, as a restarted HQPTuner.
    restart: Callable[[], Awaitable[ConnectionManager]]


#: Start a rig: ``writes`` are the files its ``/config`` posts leave behind in order, ``before`` the file the daemon
#: runs on (None for a directory without one), ``page`` its ``/config`` page and ``page_after`` that page after a post.
StartMac = Callable[..., Awaitable[MacRig]]


def saved(xml: bytes, **attrs: str) -> bytes:
    """``xml`` with each ``attr`` rewritten on its first occurrence, as a file the daemon saved."""
    for attr, value in attrs.items():
        head, found, tail = xml.partition(f' {attr}="'.encode())
        if not found:
            raise KeyError(attr)
        xml = head + found + value.encode() + b'"' + tail.partition(b'"')[2]
    return xml


@pytest.fixture
def start_mac(start_manager: StartManager, daemon: DaemonFactory, tmp_path: Path) -> Iterator[StartMac]:
    with contextlib.ExitStack() as served:

        async def start(
            *writes: bytes,
            before: bytes | None = BEFORE_XML,
            page: str = CONFIG_PAGE,
            page_after: str | None = None,
            platform: str = "Mac",
        ) -> MacRig:
            config_file = tmp_path / "hqplayer" / "hqplayerd.xml"
            config_file.parent.mkdir()
            if before is not None:
                config_file.write_bytes(before)
            answers: Sequence[bytes] = writes or (BEFORE_XML,)
            mac = serve(MacDaemon(config_file, answers, page, page_after), served)
            port, _, _ = await daemon(_platform=platform)

            async def run() -> ConnectionManager:
                manager = await start_manager(mac.port, hqp_control_port=port, hqp_config_dir=config_file.parent)
                # nothing live is carried, so what is posted is the file and the staged edits alone
                manager.readings.state = None
                return manager

            return MacRig(await run(), mac, run)

        yield start
