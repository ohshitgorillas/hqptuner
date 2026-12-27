"""What the Mac preset cases share: a rig with presets stored, the REST app over one, and what its daemon and its store
hold afterwards."""

import contextlib
from collections.abc import Awaitable, Iterator, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from apps import app_manager
from fake_mac_http import BEFORE_XML, CONFIG_PAGE, MacDaemon, serve
from fixtures_clients import Lanes, serve_lanes
from mac_rig import MacRig, MatrixSide, saved

from hqptuner.core.manager import ConnectionManager
from hqptuner.presets.store.presets import PresetStore


async def holding(start: Awaitable[MacRig], *, active: str | None = None, **presets: bytes) -> MacRig:
    """The rig with each of ``presets`` stored, ``active`` the active one, and auto-save on."""
    mac = await start
    store = mac.manager.presetops.store
    for name, xml in presets.items():
        store.save(name, xml)
    store.set_active(active)
    store.set_autosave(enabled=True)
    return mac


def posted(mac: MacRig) -> list[tuple[str, dict[str, str]]]:
    """Every post the daemon was sent, with its fields."""
    return [(post.path, post.fields) for post in mac.daemon.posts]


def applied(xml: bytes, **attrs: str) -> bytes:
    """``xml`` as a staged apply right after a load leaves it: ``attrs``, the rate family every config write pins, and
    the settings the control fake reports as running, which the apply carries."""
    return saved(xml, value="pcm", filter="0", filter1x="0", dither="0", auto_family="1", **attrs)


def safety_copies(state: Path) -> int:
    """How many safety copies stand in the backup directory of the manager started over ``state``."""
    return len(list((state / "backups").glob("*.zip")))


_QUIET = MatrixSide()


@dataclass(frozen=True)
class MacApi:
    """The REST app over a Mac daemon, and that daemon."""

    lanes: Lanes
    daemon: MacDaemon

    @property
    def manager(self) -> ConnectionManager:
        return app_manager(self.lanes.client)

    @property
    def store(self) -> PresetStore:
        return self.manager.presetops.store

    def paths(self) -> list[str]:
        """The path of every post the daemon was sent."""
        return self.daemon.paths()

    def post(self, path: str, **body: object) -> dict[str, Any]:
        """What the app answers a POST of ``body`` with; the settings changed live up to then are forgotten."""
        self.manager.readings.state = None
        answer: dict[str, Any] = self.lanes.post(path, body).json()
        return answer

    def stage(self, **fields: str) -> None:
        """Stage ``fields`` of the persistent lane."""
        self.lanes.post("/api/config/stage", {"http": fields})

    def staged(self) -> object:
        """The persistent fields that are staged."""
        return self.lanes.client.get("/api/config/pending").json()["http"]


@contextlib.contextmanager
def mac_api(
    state: Path,
    *writes: bytes,
    page: str = CONFIG_PAGE,
    profile_pages: Sequence[str] = (),
    matrix: MatrixSide = _QUIET,
    active: str | None = None,
    **presets: bytes,
) -> Iterator[MacApi]:
    """The app over a Mac daemon running the captured config, every store under ``state``; the arguments are
    ``start_mac``'s and ``holding``'s."""
    config_file = state / "hqplayer" / "hqplayerd.xml"
    config_file.parent.mkdir()
    config_file.write_bytes(BEFORE_XML)
    mac = MacDaemon(config_file, writes or (BEFORE_XML,), page, profile_pages=profile_pages)
    mac.leaves, mac.matrix_page = matrix.leaves, matrix.page
    with contextlib.ExitStack() as served:
        serve(mac, served)
        config = {"hqp_http_port": mac.port, "hqp_config_dir": config_file.parent, "alarm_threshold": matrix.window}
        run = contextlib.contextmanager(serve_lanes)(state, {"_platform": "Mac", **matrix.control}, **config)
        api = MacApi(served.enter_context(run), mac)
        for name, xml in presets.items():
            api.store.save(name, xml)
        api.store.set_active(active)
        api.store.set_autosave(enabled=True)
        yield api
