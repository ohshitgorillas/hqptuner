"""Persistent-config REST operations end to end through the faithful fake 8088
daemon (conftest `http_client`): backup/restore, engine attributes, preset CRUD,
Apply & Save, speaker apply, filter uploads, device rescan, and the log tail.
A route passes only if the fake daemon adopted (or served) the real wire
traffic. What an apply's preset switch does to the active preset and reports is
the apply lane's, read off a manager on the same fake."""

import contextlib
import io
import zipfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import fake_http
import pytest
from apps import closed_port
from conftest import minimal_wave
from fastapi.testclient import TestClient
from fixtures_clients import app
from narrow import FixtureError, present

from hqptuner.core.manager import ConnectionManager
from hqptuner.presets import presetlane

# --- backup / restore ---------------------------------------------------------


def test_backup_is_served_as_a_zip_download(http_client: TestClient) -> None:
    assert http_client.get("/api/backup").headers["content-type"] == "application/zip"


def test_backup_archive_carries_the_working_config(http_client: TestClient) -> None:
    archive = zipfile.ZipFile(io.BytesIO(http_client.get("/api/backup").content))
    assert "hqplayerd.xml" in archive.namelist()


def test_device_rescan_makes_the_config_form_available(http_client: TestClient) -> None:
    # the rescan refetches the forms, so /config serves even though the manager
    # never completed a control-lane connect
    http_client.post("/api/config/refresh")
    assert http_client.get("/api/config").status_code == 200


# --- engine attributes (config-file-only lane) ----------------------------------


def test_engine_read_serves_the_hardware_attrs(http_client: TestClient) -> None:
    assert http_client.get("/api/engine").json()["engine"]["cuda"] == "1"


def test_engine_apply_rejects_an_unknown_attribute(http_client: TestClient) -> None:
    assert http_client.post("/api/engine", json={"overrides": {"bogus": "1"}}).status_code == 422


def test_engine_apply_rejects_a_value_outside_its_domain(http_client: TestClient) -> None:
    assert http_client.post("/api/engine", json={"overrides": {"cuda": "5"}}).status_code == 422


# --- preset CRUD over REST ------------------------------------------------------


def _save(client: TestClient, name: str) -> None:
    # nothing is staged, so the save rides an apply of the "(no preset)" switch
    client.post("/api/config/apply", json={"switch_to": "", "save": {"name": name}})


def test_previewing_a_missing_preset_is_not_found(http_client: TestClient) -> None:
    assert http_client.get("/api/preset/Nope").status_code == 404


# The picker's "(no preset)" option carries the EMPTY name, so its preview is
# `GET /api/preset/`. Starlette's default path convertor is `[^/]+`, which cannot
# match an empty segment: the request fell past the route into the SPA mount and
# came back as a bare 404, which the browser showed as "Failed: Error: Not
# found". The read lane had always served the empty name — it was unreachable
# over HTTP, so only a request through the app can pin this.


def test_the_no_preset_option_previews_the_running_config(http_client: TestClient) -> None:
    # nothing is stored under the empty name, so the preview is the config the
    # daemon is running right now — the fake's title
    assert http_client.get("/api/preset/").json()["config"]["title"] == "Opal"


def test_a_preset_name_carrying_a_path_separator_is_refused(http_client: TestClient) -> None:
    # reaching the empty name must not also let a name walk out of the store:
    # store.presets' name validation is what refuses this, and it still does
    assert http_client.get("/api/preset/sub/Kept").status_code == 422


def test_loading_a_missing_preset_is_not_found(http_client: TestClient) -> None:
    assert http_client.post("/api/config/apply", json={"switch_to": "Nope"}).status_code == 404


# --- Apply & Save ---------------------------------------------------------------


@dataclass(frozen=True)
class AppliedAndSaved:
    """What an Apply & Save of one staged edit left: the name the answer reports the preset saved under, and the title
    the stored preset holds when it is read back."""

    saved_name: str
    stored_title: str


def drive_apply_and_save(root: Path) -> AppliedAndSaved:
    """The app on the fake 8088 daemon: one edit staged, applied and saved as a preset, the preset read back."""
    with contextlib.ExitStack() as stack:
        serving = fake_http.spawn(fake_http.state())
        daemon = next(serving)
        stack.callback(next, serving, None)
        clients = app(daemon, root, closed_port(), None)
        client = next(clients)
        stack.callback(next, clients, None)
        client.post("/api/config/stage", json={"http": {"title": "Renamed"}})
        resp = client.post("/api/config/apply", json={"save": {"name": "Kept"}})
        return AppliedAndSaved(resp.json()["saved"]["name"], client.get("/api/preset/Kept").json()["config"]["title"])


@pytest.fixture(scope="module")
def applied_and_saved(tmp_path_factory: pytest.TempPathFactory) -> AppliedAndSaved:
    """One Apply & Save, driven once for the module."""
    return drive_apply_and_save(tmp_path_factory.mktemp("applied-and-saved"))


def test_apply_and_save_reports_the_saved_preset(applied_and_saved: AppliedAndSaved) -> None:
    assert applied_and_saved.saved_name == "Kept"


def test_apply_and_save_persists_the_applied_edit_into_the_preset(applied_and_saved: AppliedAndSaved) -> None:
    assert applied_and_saved.stored_title == "Renamed"


# --- applying "(no preset)": drop the bookmark, leave the daemon alone ---------
#
# HQPlayer runs one settings file whether a preset is active or not, and nobody
# ever stored a before-the-preset copy — so unloading cannot mean "put the old
# settings back". It drops HQPTuner's active-preset bookmark and touches nothing
# else: no restore, no restart, no backup fetch.


@pytest.mark.parametrize("switch_to", ["Kept", ""], ids=["a-preset", "no-preset"])
async def test_applying_a_switch_sets_or_clears_the_active_preset(
    http_manager: ConnectionManager, switch_to: str
) -> None:
    await presetlane.save(http_manager, "Kept")
    await presetlane.save(http_manager, "Other")
    if presetlane.listing(http_manager).active != "Other":
        raise FixtureError(reason="saving Other did not make it the active preset to switch away from")
    await http_manager.applyops.apply({}, {}, switch_to)
    assert presetlane.listing(http_manager).active == switch_to


@pytest.mark.parametrize("switch_to", ["Kept", ""], ids=["a-preset", "no-preset"])
async def test_applying_a_switch_reports_the_preset_it_switched_to(
    http_manager: ConnectionManager, switch_to: str
) -> None:
    await presetlane.save(http_manager, "Kept")
    report = await http_manager.applyops.apply({}, {}, switch_to)
    assert present(report.switched).name == switch_to


def test_applying_no_preset_sends_no_restore_to_the_daemon(
    http_client: TestClient, http_daemon: dict[str, Any]
) -> None:
    # asserted at the wire: the fake counts POST /restore arrivals, and an unload
    # that routed through the load path would restart the daemon mid-playback
    _save(http_client, "Kept")
    before = http_daemon["_restore_attempts"]
    http_client.post("/api/config/apply", json={"switch_to": ""})
    assert http_daemon["_restore_attempts"] == before


# --- speaker processing apply ---------------------------------------------------


def test_speakers_apply_rejects_an_out_of_range_level(http_client: TestClient) -> None:
    resp = http_client.post("/api/speakers", json={"channels": {"0": {"level": "999"}}})
    assert resp.status_code == 422


# --- convolution filter uploads --------------------------------------------------


def test_filter_upload_returns_the_daemon_home_path(http_client: TestClient) -> None:
    resp = http_client.post("/api/matrix/filter", files={"file": ("probe.wav", minimal_wave(), "audio/wav")})
    assert resp.json()["path"] == "/x/home/probe.wav"


def test_filter_upload_refuses_a_non_filter_extension(http_client: TestClient) -> None:
    resp = http_client.post("/api/matrix/filter", files={"file": ("payload.exe", b"MZ", "application/x-dos")})
    assert resp.status_code == 422


# --- log tail --------------------------------------------------------------------


def test_log_tail_serves_the_daemons_log(http_client: TestClient) -> None:
    assert http_client.get("/api/log", params={"lines": 5}).json()["lines"][-1] == "log line 60"


def test_log_tail_clamps_the_requested_line_count_to_at_least_one(http_client: TestClient) -> None:
    assert len(http_client.get("/api/log", params={"lines": 0}).json()["lines"]) == 1
