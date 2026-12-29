"""A preset holding ``sdm_nocleanup``, saved on HQPlayer 6.3 and used there or on 6.2, which has no such attribute.

What reaches the daemon is read off the archive the fake received, and the stored preset off the preset store's file.
The daemon says which of the two it is by its ``/config`` page. The fake becomes a 6.2 one in place and the app is not
told, so the last page it read is still the 6.3 one.
"""

import io
import zipfile
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import fake_http
import pytest
from apps import app_manager
from fake_config_xml import elem_attr
from fake_mac_http import BEFORE_XML, CONFIG_PAGE
from fastapi.testclient import TestClient
from mac_preset_rig import holding, preset_attributes
from mac_rig import StartMac, saved

from hqptuner.presets import presetlane
from hqptuner.presets.store.presets import PresetStore

RUNNING = "hqplayerd.xml"
MIRROR = "data/cfgs/Kept.xml"

#: The daemon a preset saved with the setting on is loaded on, and the attribute it is sent.
RELEASES = [("6.3", "1"), ("6.2", None)]

#: A Mac page and config file of a daemon without the setting, and a preset that holds it.
MAC_PAGE_WITHOUT = CONFIG_PAGE.replace('<input type="checkbox" name="sdm_nocleanup" value="1"/>', "")
MAC_FILE_WITHOUT = BEFORE_XML.replace(b' sdm_nocleanup="0"', b"")
MAC_PRESET = saved(BEFORE_XML, sdm_nocleanup="1")


@pytest.fixture
def http_daemon() -> Iterator[dict[str, Any]]:
    """A 6.3 daemon with the setting on, in place of the shared one."""
    yield from fake_http.spawn(fake_http.state(_nocleanup_box=True, sdm_nocleanup="1"), in_process=True)


def _save(client: TestClient, *, autosave: bool = False) -> None:
    client.post("/api/profile/save", json={"name": "Kept"})
    client.post("/api/autosave", json={"enabled": autosave})


def _load(client: TestClient) -> None:
    client.post("/api/profile/load", json={"name": "Kept"})


def _become(daemon: dict[str, Any], release: str) -> None:
    daemon.update(_nocleanup_box=release == "6.3", sdm_nocleanup=None)


def _uploaded(daemon: dict[str, Any], member: str) -> bytes:
    with zipfile.ZipFile(io.BytesIO(daemon["_restore_bytes"])) as archive:
        return archive.read(member)


def _stored(tmp_path: Path) -> bytes:
    return PresetStore(tmp_path / "presets").read("Kept")


def _nocleanup(xml: bytes) -> str | None:
    return elem_attr(xml, "engine", "sdm_nocleanup")


# --- a load -----------------------------------------------------------------


def test_a_preset_saved_with_it_on_switches_it_back_on(http_client: TestClient, http_daemon: dict[str, Any]) -> None:
    _save(http_client)
    http_daemon["sdm_nocleanup"] = "0"
    _load(http_client)
    assert http_daemon["sdm_nocleanup"] == "1"


@pytest.mark.parametrize("member", [RUNNING, MIRROR])
@pytest.mark.parametrize(("release", "value"), RELEASES)
def test_a_load_uploads_the_attribute_only_to_a_daemon_that_has_it(
    http_client: TestClient, http_daemon: dict[str, Any], member: str, release: str, value: str | None
) -> None:
    _save(http_client)
    _become(http_daemon, release)
    _load(http_client)
    assert _nocleanup(_uploaded(http_daemon, member)) == value


@pytest.mark.parametrize(("release", "value"), RELEASES)
def test_a_load_reads_the_page_itself_when_none_was_read_before(
    http_client: TestClient, http_daemon: dict[str, Any], release: str, value: str | None
) -> None:
    _save(http_client)
    _become(http_daemon, release)
    app_manager(http_client).readings.config_form = None
    _load(http_client)
    assert _nocleanup(_uploaded(http_daemon, RUNNING)) == value


def test_a_load_on_6_2_leaves_every_other_byte_as_saved(
    http_client: TestClient, http_daemon: dict[str, Any], tmp_path: Path
) -> None:
    _save(http_client)
    _become(http_daemon, "6.2")
    _load(http_client)
    assert _uploaded(http_daemon, MIRROR) == _stored(tmp_path).replace(b' sdm_nocleanup="1"', b"")


def test_a_load_from_a_daemon_whose_page_does_not_answer_uploads_the_preset_as_saved(
    http_client: TestClient, http_daemon: dict[str, Any]
) -> None:
    _save(http_client)
    _become(http_daemon, "6.2")
    http_daemon["_fail_paths"] = ["/config"]
    _load(http_client)
    assert _nocleanup(_uploaded(http_daemon, RUNNING)) == "1"


def test_a_preset_loaded_on_6_2_and_again_on_6_3_switches_it_on(
    http_client: TestClient, http_daemon: dict[str, Any]
) -> None:
    _save(http_client)
    _become(http_daemon, "6.2")
    _load(http_client)
    http_daemon["_nocleanup_box"] = True
    _load(http_client)
    assert http_daemon["sdm_nocleanup"] == "1"


async def test_a_mac_page_without_the_box_loads_the_preset(start_mac: StartMac) -> None:
    mac = await holding(start_mac(MAC_FILE_WITHOUT, before=MAC_FILE_WITHOUT, page=MAC_PAGE_WITHOUT), Lounge=MAC_PRESET)
    loaded = await presetlane.load(mac.manager, "Lounge")
    assert loaded.name == "Lounge"


# --- the stored file, with auto-save folding into it --------------------------


@pytest.mark.parametrize("autosave", [False, True], ids=["autosave off", "autosave on"])
def test_a_switch_to_the_preset_on_6_2_leaves_the_setting_in_its_stored_file(
    http_client: TestClient, http_daemon: dict[str, Any], tmp_path: Path, *, autosave: bool
) -> None:
    _save(http_client, autosave=autosave)
    _become(http_daemon, "6.2")
    http_client.post("/api/config/apply", json={"switch_to": "Kept"})
    assert _nocleanup(_stored(tmp_path)) == "1"


def _apply_title(client: TestClient) -> None:
    client.post("/api/config/stage", json={"http": {"title": "Renamed"}})
    client.post("/api/config/apply")


def test_a_later_autosave_on_6_2_keeps_the_setting_in_the_stored_file(
    http_client: TestClient, http_daemon: dict[str, Any], tmp_path: Path
) -> None:
    _save(http_client, autosave=True)
    _become(http_daemon, "6.2")
    http_client.post("/api/config/apply", json={"switch_to": "Kept"})
    _apply_title(http_client)
    stored = _stored(tmp_path)
    assert (elem_attr(stored, "title", "value"), _nocleanup(stored)) == ("Renamed", "1")


def test_an_autosave_on_6_3_stores_the_setting_that_runs(
    http_client: TestClient, http_daemon: dict[str, Any], tmp_path: Path
) -> None:
    _save(http_client, autosave=True)
    http_daemon["sdm_nocleanup"] = "0"
    _apply_title(http_client)
    assert _nocleanup(_stored(tmp_path)) == "0"


async def test_an_autosave_on_a_mac_page_without_the_box_keeps_the_setting(start_mac: StartMac) -> None:
    mac = await holding(
        start_mac(MAC_FILE_WITHOUT, before=MAC_FILE_WITHOUT, page=MAC_PAGE_WITHOUT), active="Lounge", Lounge=MAC_PRESET
    )
    await presetlane.autosave(mac.manager)
    assert preset_attributes(mac.manager, "engine", "sdm_nocleanup") == ("1",)


# --- the copy an engine apply carries under auto-save ---------------------------


@pytest.mark.parametrize("reread", [False, True], ids=["last page a 6.3 one", "page read since"])
@pytest.mark.parametrize(("release", "value"), RELEASES)
def test_an_engine_apply_uploads_the_presets_copy_with_the_attribute_only_to_a_daemon_that_has_it(
    http_client: TestClient, http_daemon: dict[str, Any], release: str, value: str | None, *, reread: bool
) -> None:
    _save(http_client, autosave=True)
    _become(http_daemon, release)
    if reread:
        http_client.post("/api/config/refresh")
    http_client.post("/api/engine", json={"overrides": {"cuda": "0"}})
    assert _nocleanup(_uploaded(http_daemon, MIRROR)) == value
