"""Deleting a station takes every record kept under its name.

A station is a saved config preset. Its records are the daemon's ``data/cfgs/<name>.xml`` mirror, the store file, the
live snapshots, the listening mode and the auto-pilot record. The matrix profile membership lives inside the store
file. A station saved later under the same name must start empty, and a mirror left on the daemon would bring the
station back on the next start (``presetlane.migrate_once`` imports any mirror the store lacks).

The daemon is a real HTTP server on a real socket: its ``/backup/settings.zip`` carries the mirrors it holds, and
``POST /config/profile/delete`` removes the one named by the ``profile`` field, or fails, or ignores the request, as a
case arms it. ``fake_http`` has no profile delete of its own, so this file's handler serves it on ``fake_http.spawn``.
"""

import io
import zipfile
from collections.abc import AsyncIterator, Iterator
from http.server import BaseHTTPRequestHandler
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs

import fake_http
import httpx
import pytest
from virtual_clock import VirtualClock

from hqptuner.conf.httpconf import HttpConfigClient
from hqptuner.config import Config
from hqptuner.core.manager import ConnectionManager
from hqptuner.presets import stationops
from hqptuner.presets.store.live import LiveRecord
from hqptuner.presets.store.presets import PresetNotFoundError

GONE = "Den"
KEPT = "Office"
XML = b"<hqplayer/>"
RECORD = LiveRecord(chain="pcm", fields={"filter": "12"}, names={"filter": "poly-sinc-gauss-long"})

#: What the daemon does with ``POST /config/profile/delete``.
REMOVES = "removes"
IGNORES = "ignores"
REFUSES = "refuses"


def _daemon_handler(st: dict[str, Any]) -> type[BaseHTTPRequestHandler]:
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            if self.path != "/backup/settings.zip":
                self.send_response(404)
                self.end_headers()
                return
            out = io.BytesIO()
            with zipfile.ZipFile(out, "w") as z:
                z.writestr("hqplayerd.xml", XML)
                for name in st["mirrors"]:
                    z.writestr(f"data/cfgs/{name}.xml", XML)
            self.send_response(200)
            self.end_headers()
            self.wfile.write(out.getvalue())

        def do_POST(self) -> None:
            body = self.rfile.read(int(self.headers.get("Content-Length", "0")))
            st["posts"].append((self.path, parse_qs(body.decode())))
            status = 500 if st["delete"] == REFUSES else 200
            if self.path == "/config/profile/delete" and st["delete"] == REMOVES:
                for name in parse_qs(body.decode()).get("profile", []):
                    st["mirrors"].discard(name)
            self.send_response(status)
            self.end_headers()
            self.wfile.write(b"<html/>")

        def log_message(self, *_: object) -> None:
            pass

    return Handler


@pytest.fixture
def daemon() -> Iterator[dict[str, Any]]:
    """The daemon holding a mirror for each of the two stations, answering a delete by removing the mirror."""
    st: dict[str, Any] = {"mirrors": {GONE, KEPT}, "posts": [], "delete": REMOVES}
    yield from fake_http.spawn(st, handler=_daemon_handler(st))


@pytest.fixture
async def manager(daemon: dict[str, Any], tmp_path: Path) -> AsyncIterator[ConnectionManager]:
    """A manager whose store holds both stations, each with a snapshot, a listening mode and an auto-pilot record."""
    cfg = Config(
        preset_dir=tmp_path / "presets",
        backup_dir=tmp_path / "backups",
        live_preset_file=tmp_path / "live-presets.json",
        matrix_mode_file=tmp_path / "matrixmodes.json",
        autopilot_file=tmp_path / "autopilot.json",
    )
    mgr = ConnectionManager(cfg, HttpConfigClient("127.0.0.1", daemon["_port"], "u", "p"), VirtualClock())
    ops = mgr.presetops
    for station in (GONE, KEPT):
        ops.store.save(station, XML)
        ops.live_presets.save("alpha", RECORD, [station])
        ops.matrix_modes.write(station, "headphones")
        ops.autopilot.set_for_preset(station, enabled=True)
    ops.store.set_active(KEPT)
    yield mgr
    await mgr.require_http().aclose()


def _records(mgr: ConnectionManager, station: str) -> dict[str, bool]:
    ops = mgr.presetops
    return {
        "store file": ops.store.exists(station),
        "snapshots": bool(ops.live_presets.all(station)),
        "listening mode": station in ops.matrix_modes.read(),
        "auto-pilot record": ops.autopilot.for_preset(station),
    }


async def test_deleting_a_station_removes_its_mirror_from_the_daemons_archive(
    manager: ConnectionManager, daemon: dict[str, Any]
) -> None:
    await stationops.delete_station(manager, GONE)
    assert daemon["mirrors"] == {KEPT}


@pytest.mark.parametrize(
    ("mirrored", "posted"),
    [
        pytest.param(True, [("/config/profile/delete", {"profile": [GONE]})], id="mirror-held"),
        pytest.param(False, [], id="no-mirror"),
    ],
)
async def test_the_daemon_is_asked_to_delete_the_mirror_only_when_its_archive_holds_one(
    manager: ConnectionManager,
    daemon: dict[str, Any],
    *,
    mirrored: bool,
    posted: list[tuple[str, dict[str, list[str]]]],
) -> None:
    if not mirrored:
        daemon["mirrors"].discard(GONE)
    await stationops.delete_station(manager, GONE)
    assert daemon["posts"] == posted


async def test_deleting_a_station_takes_every_record_kept_under_its_name(manager: ConnectionManager) -> None:
    await stationops.delete_station(manager, GONE)
    assert _records(manager, GONE) == {
        "store file": False,
        "snapshots": False,
        "listening mode": False,
        "auto-pilot record": False,
    }


async def test_deleting_a_station_leaves_every_record_of_the_others(manager: ConnectionManager) -> None:
    await stationops.delete_station(manager, GONE)
    assert _records(manager, KEPT) == {
        "store file": True,
        "snapshots": True,
        "listening mode": True,
        "auto-pilot record": True,
    }


async def test_deleting_the_loaded_station_clears_the_active_pointer_and_sends_no_restore(
    manager: ConnectionManager, daemon: dict[str, Any]
) -> None:
    manager.presetops.store.set_active(GONE)
    await stationops.delete_station(manager, GONE)
    assert (manager.presetops.store.active, [path for path, _ in daemon["posts"]]) == (
        None,
        ["/config/profile/delete"],
    )


@pytest.mark.parametrize("answer", [REFUSES, IGNORES])
async def test_a_daemon_that_fails_to_remove_the_mirror_leaves_every_local_record_in_place(
    manager: ConnectionManager, daemon: dict[str, Any], answer: str
) -> None:
    daemon["delete"] = answer
    with pytest.raises((httpx.HTTPError, stationops.MirrorNotRemovedError)):
        await stationops.delete_station(manager, GONE)
    assert _records(manager, GONE) == {
        "store file": True,
        "snapshots": True,
        "listening mode": True,
        "auto-pilot record": True,
    }


async def test_deleting_a_station_the_store_does_not_hold_raises_not_found_and_asks_the_daemon_nothing(
    manager: ConnectionManager, daemon: dict[str, Any]
) -> None:
    with pytest.raises(PresetNotFoundError):
        await stationops.delete_station(manager, "Nowhere")
    assert daemon["posts"] == []
