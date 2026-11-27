"""Renaming a station moves every record kept under its name.

A station is a saved config preset. Its records are the daemon's ``data/cfgs/<name>.xml`` mirror, the store file, the
live snapshots, the listening mode and the auto-pilot record. The matrix profile membership lives inside the store
file and rides with it. After a rename nothing reads under the old name, and a station saved later under the old name
starts empty.

The daemon is the real HTTP server of ``test_station_delete``: its ``/backup/settings.zip`` carries the mirrors it
holds and ``POST /config/profile/delete`` removes the one named by the ``profile`` field, or fails, or ignores the
request, as a case arms it. A restore would arrive as another POST, which the fake records.
"""

import io
import itertools
import zipfile
from collections.abc import AsyncIterator, Callable, Iterator
from http.server import BaseHTTPRequestHandler
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs

import fake_http
import httpx
import pytest
from test_station_delete import GONE, IGNORES, KEPT, RECORD, REFUSES, REMOVES, XML
from virtual_clock import VirtualClock

from hqptuner.conf.httpconf import HttpConfigClient
from hqptuner.config import Config
from hqptuner.core.manager import ConnectionManager
from hqptuner.presets import stationops
from hqptuner.presets.presetops import PresetOps
from hqptuner.presets.store.presets import InvalidPresetNameError, PresetNotFoundError

NEW = "Day"
DELETE_OLD = ("/config/profile/delete", {"profile": [GONE]})


def serve(st: dict[str, Any]) -> type[BaseHTTPRequestHandler]:
    """The daemon's two routes this file reads: the archive of its mirrors and the profile delete."""

    class Handler(BaseHTTPRequestHandler):
        def _answer(self, status: int, body: bytes) -> None:
            self.send_response(status)
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self) -> None:
            archive = io.BytesIO()
            with zipfile.ZipFile(archive, "w") as z:
                z.writestr("hqplayerd.xml", XML)
                for mirror in st["mirrors"]:
                    z.writestr(f"data/cfgs/{mirror}.xml", XML)
            self._answer(200 if self.path == "/backup/settings.zip" else 404, archive.getvalue())

        def do_POST(self) -> None:
            form = parse_qs(self.rfile.read(int(self.headers.get("Content-Length", "0"))).decode())
            st["posts"].append((self.path, form))
            if st["delete"] == REMOVES:
                st["mirrors"] -= set(form.get("profile", []))
            self._answer(500 if st["delete"] == REFUSES else 200, b"<html/>")

        def log_message(self, *_: object) -> None:
            pass

    return Handler


@pytest.fixture
def fake_daemon() -> Iterator[dict[str, Any]]:
    """The daemon holding a mirror for each of the two stations, answering a delete by removing the mirror."""
    st: dict[str, Any] = {"mirrors": {GONE, KEPT}, "posts": [], "delete": REMOVES}
    yield from fake_http.spawn(st, handler=serve(st))


#: Each record kept beside the mirror: how it is seeded under a station, and how it reads back under one.
RECORDS: dict[str, tuple[Callable[[PresetOps, str], object], Callable[[PresetOps, str], bool]]] = {
    "store file": (lambda ops, who: ops.store.save(who, XML), lambda ops, who: ops.store.exists(who)),
    "snapshots": (
        lambda ops, who: ops.live_presets.save("alpha", RECORD, [who]),
        lambda ops, who: bool(ops.live_presets.all(who)),
    ),
    "listening mode": (
        lambda ops, who: ops.matrix_modes.write(who, "headphones"),
        lambda ops, who: who in ops.matrix_modes.read(),
    ),
    "auto-pilot record": (
        lambda ops, who: ops.autopilot.set_for_preset(who, enabled=True),
        lambda ops, who: ops.autopilot.for_preset(who),
    ),
}
NOTHING = dict.fromkeys(RECORDS, False)
EVERYTHING = dict.fromkeys(RECORDS, True)
STATE_FILES = {
    "preset_dir": "presets",
    "backup_dir": "backups",
    "live_preset_file": "live-presets.json",
    "matrix_mode_file": "matrixmodes.json",
    "autopilot_file": "autopilot.json",
}


@pytest.fixture
async def mgr(fake_daemon: dict[str, Any], tmp_path: Path) -> AsyncIterator[ConnectionManager]:
    """A manager whose store holds both stations, each carrying every record."""
    paths: dict[str, Any] = {key: tmp_path / leaf for key, leaf in STATE_FILES.items()}
    config = Config(**paths)
    http = HttpConfigClient("127.0.0.1", fake_daemon["_port"], "u", "p")
    manager = ConnectionManager(config, http, VirtualClock())
    for station, (seed, _) in itertools.product((GONE, KEPT), RECORDS.values()):
        seed(manager.presetops, station)
    manager.presetops.store.set_active(KEPT)
    yield manager
    await http.aclose()


def held(manager: ConnectionManager, station: str) -> dict[str, bool]:
    """Which of the records kept beside the mirror read under ``station``."""
    return {label: read(manager.presetops, station) for label, (_, read) in RECORDS.items()}


async def test_renaming_a_station_moves_every_record_to_the_new_name_and_leaves_none_under_the_old(
    mgr: ConnectionManager,
) -> None:
    await stationops.rename_station(mgr, GONE, NEW)
    assert (held(mgr, GONE), held(mgr, NEW)) == (NOTHING, EVERYTHING)


async def test_renaming_a_station_leaves_every_record_of_the_others(mgr: ConnectionManager) -> None:
    await stationops.rename_station(mgr, GONE, NEW)
    assert held(mgr, KEPT) == EVERYTHING


async def test_the_old_name_is_gone_from_the_daemons_archive_and_nothing_is_restored(
    mgr: ConnectionManager, fake_daemon: dict[str, Any]
) -> None:
    await stationops.rename_station(mgr, GONE, NEW)
    assert (fake_daemon["mirrors"], fake_daemon["posts"]) == ({KEPT}, [DELETE_OLD])


async def test_renaming_the_loaded_station_keeps_it_loaded_under_the_new_name_without_a_restore(
    mgr: ConnectionManager, fake_daemon: dict[str, Any]
) -> None:
    mgr.presetops.store.set_active(GONE)
    await stationops.rename_station(mgr, GONE, NEW)
    assert (mgr.presetops.store.active, fake_daemon["posts"]) == (NEW, [DELETE_OLD])


async def test_renaming_onto_a_held_name_leaves_nothing_of_the_station_it_replaces(
    mgr: ConnectionManager, fake_daemon: dict[str, Any]
) -> None:
    ops = mgr.presetops
    ops.live_presets.save("beta", RECORD, [KEPT])
    ops.matrix_modes.write(KEPT, "speakers")
    await stationops.rename_station(mgr, GONE, KEPT)
    assert (set(ops.live_presets.all(KEPT)), ops.matrix_modes.read(), len(fake_daemon["mirrors"])) == (
        {"alpha"},
        {KEPT: "headphones"},
        0,
    )


@pytest.mark.parametrize("answer", [REFUSES, IGNORES])
async def test_a_daemon_that_fails_to_remove_the_mirror_moves_nothing(
    mgr: ConnectionManager, fake_daemon: dict[str, Any], answer: str
) -> None:
    fake_daemon["delete"] = answer
    with pytest.raises((httpx.HTTPError, stationops.MirrorNotRemovedError)):
        await stationops.rename_station(mgr, GONE, NEW)
    assert (held(mgr, GONE), held(mgr, NEW)) == (EVERYTHING, NOTHING)


async def test_renaming_a_station_to_its_own_name_changes_nothing_and_asks_the_daemon_nothing(
    mgr: ConnectionManager, fake_daemon: dict[str, Any]
) -> None:
    await stationops.rename_station(mgr, GONE, GONE)
    assert (held(mgr, GONE), fake_daemon["posts"]) == (EVERYTHING, [])


@pytest.mark.parametrize(
    ("old", "new", "refusal"),
    [
        pytest.param("Nowhere", NEW, PresetNotFoundError, id="absent-station"),
        pytest.param(GONE, "", InvalidPresetNameError, id="unusable-new-name"),
    ],
)
async def test_a_rename_the_store_refuses_asks_the_daemon_nothing_and_moves_nothing(
    mgr: ConnectionManager, fake_daemon: dict[str, Any], old: str, new: str, refusal: type[Exception]
) -> None:
    with pytest.raises(refusal):
        await stationops.rename_station(mgr, old, new)
    assert (held(mgr, GONE), fake_daemon["posts"]) == (EVERYTHING, [])
