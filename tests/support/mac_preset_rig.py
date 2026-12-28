"""What the Mac preset cases share: a rig with presets stored, the REST app over one, and what its daemon and its store
hold afterwards."""

import contextlib
import re
from collections.abc import Awaitable, Iterator, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from apps import app_manager
from fake_mac_http import CONFIG_PAGE, MacDaemon
from fixtures_clients import Lanes, serve_lanes
from mac_rig import MacRig, MatrixSide, mac_daemon, saved

from hqptuner.core.manager import ConnectionManager
from hqptuner.presets import presetlane
from hqptuner.presets.store.presets import PresetStore

#: HQPlayer's own entry for ``Lounge`` saved and deleted, each post with the profile it names.
SAVE = ("/config/profile/save", "Lounge")
DELETE = ("/config/profile/delete", "Lounge")


def armed(store: PresetStore, active: str | None, presets: Mapping[str, bytes]) -> None:
    """Store ``presets``, make ``active`` the active one and turn auto-save on."""
    for name, xml in presets.items():
        store.save(name, xml)
    store.set_active(active)
    store.set_autosave(enabled=True)


async def holding(start: Awaitable[MacRig], *, active: str | None = None, **presets: bytes) -> MacRig:
    """The rig with each of ``presets`` stored, ``active`` the active one, and auto-save on."""
    mac = await start
    armed(mac.manager.presetops.store, active, presets)
    return mac


async def loaded(mac: MacRig) -> MacRig:
    """The rig once the preset ``Lounge`` was loaded."""
    await presetlane.load(mac.manager, "Lounge")
    return mac


def posted(mac: MacRig) -> list[tuple[str, dict[str, str]]]:
    """Every post the daemon was sent, with its fields."""
    return [(post.path, post.fields) for post in mac.daemon.posts]


def named(mac: MacDaemon) -> list[tuple[str, str]]:
    """The posts the daemon was sent, each with the profile it names."""
    return [(post.path, post.fields.get("profile_name", post.fields.get("profile", ""))) for post in mac.posts]


def applied(xml: bytes, **attrs: str) -> bytes:
    """``xml`` as a staged apply right after a load leaves it: ``attrs``, the rate family every config write pins, and
    the settings the control fake reports as running, which the apply carries."""
    return saved(xml, value="pcm", filter="0", filter1x="0", dither="0", auto_family="1", **attrs)


def preset_attributes(manager: ConnectionManager, element: str, *names: str) -> tuple[str | None, ...]:
    """The named attributes of one element of the preset ``Lounge`` as stored."""
    tag = re.search(rf"<{element} [^>]*>", manager.presetops.store.read("Lounge").decode())
    found = dict(re.findall(r'(\w+)="([^"]*)"', tag.group(0) if tag else ""))
    return tuple(found.get(name) for name in names)


def preset_device(manager: ConnectionManager) -> tuple[str | None, ...]:
    """The ``coreaudio`` device the preset ``Lounge`` names."""
    return preset_attributes(manager, "coreaudio", "device", "dev_name")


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
    with contextlib.ExitStack() as served:
        mac = mac_daemon(state, served, writes, matrix, page=page, profile_pages=profile_pages)
        config = {"hqp_http_port": mac.port, "hqp_config_dir": mac.config_file.parent, "alarm_threshold": matrix.window}
        run = contextlib.contextmanager(serve_lanes)(state, {"_platform": "Mac", **matrix.control}, **config)
        api = MacApi(served.enter_context(run), mac)
        armed(api.store, active, presets)
        yield api
