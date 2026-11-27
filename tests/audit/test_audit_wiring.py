"""The audit log the existing write paths feed.

Every write HQPTuner makes is supposed to leave a JSONL record behind, one per
line, under an envelope of ``ts``/``seq``/``event`` plus the event's own fields.
These cases drive the real REST surface against the faithful fake 8088 daemon
and read the file back with a plain ``json.loads`` per line, never through the
audit module's own reader — a log nothing but its own reader can parse is not a
forensic record.

The file exists to answer one question after a bad apply: *what was staged when
the user pressed Apply*. The pending buffer is cleared by a successful apply, so
``test_the_apply_record_carries_the_staged_value_the_apply_itself_cleared`` is
the load-bearing case here: it can only pass if the record was captured at
entry, and it asserts the staged *value*, because a log of field names with no
payload answers nothing.
"""

import json
from collections.abc import Callable
from pathlib import Path
from typing import Any, NamedTuple

import pytest
from audit_records import last, records
from audit_scenes import audit_rig
from fake_config_xml import cfg_xml
from fake_http import state
from fastapi.testclient import TestClient
from fixtures_clients import CREDENTIAL
from state_import import PRESET_XML, export, store_config, upload

from hqptuner.presets.store.presets import PresetStore

ROW0 = {"source": "0", "gain": "0", "gainunit": "dB", "mixdown": "0", "process": ""}
ROW1 = {"source": "1", "gain": "-3", "gainunit": "dB", "mixdown": "1", "process": ""}

#: The preset the archive source saves and deletes again, so its export carries an empty preset store.
SOURCE_PRESET = "Source"


# --- the app under test, with and without a debug log -------------------------


# --- reading the log back, independently of the module that writes it ---------


def events(path: Path) -> list[str]:
    return [str(rec.get("event")) for rec in records(path)]


def stray_files(root: Path) -> list[str]:
    """Everything under the app's directories that is not one of its documented
    artifacts — the pre-apply backup archive and the preset store. Any other
    file the app wrote is a log by another name."""
    return sorted(
        str(p.relative_to(root))
        for p in root.rglob("*")
        if p.is_file() and p.name != "pre-apply-settings.zip" and "presets" not in p.relative_to(root).parts
    )


# --- driving the write paths --------------------------------------------------


def stage_title(client: TestClient, value: str = "Renamed") -> None:
    client.post("/api/config/stage", json={"http": {"title": value}})


def apply_profile_save(client: TestClient, name: str, *rows: dict[str, str], presets: list[str] | None = None) -> None:
    """Stage the matrix profile-save verb the way the UI does (an http-lane
    field carrying a JSON payload) and apply it."""
    payload: dict[str, Any] = {"name": name, "rows": list(rows) or [ROW0]}
    if presets is not None:
        payload["presets"] = presets
    client.post("/api/config/stage", json={"http": {"matrix_profile_save": json.dumps(payload)}})
    client.post("/api/config/apply")


def seed_preset(tmp_path: Path, name: str = "Office") -> None:
    """A stored preset for a fan-out to land in — a full 6.0.4-shaped snapshot."""
    PresetStore(tmp_path / "presets").save(name, cfg_xml(state(title="Office desk")))


def save_preset(client: TestClient, name: str) -> None:
    # nothing is staged, so the save rides an apply of the "(no preset)" switch
    client.post("/api/config/apply", json={"switch_to": "", "save": {"name": name}})


def import_preset_store(client: TestClient, tmp_path: Path) -> None:
    """Import an archive whose preset store holds no preset."""
    source = store_config(tmp_path / "source")
    # an export carries only a preset store something wrote, so the source
    # writes one with a save and empties it again with the delete
    store = PresetStore(source.preset_dir)
    store.save(SOURCE_PRESET, PRESET_XML)
    store.delete(SOURCE_PRESET)
    upload(client, export(source))


def import_preset_store_then_save(client: TestClient, tmp_path: Path, name: str = "Kept") -> None:
    """Replace the preset store by a state import, then save ``name``."""
    import_preset_store(client, tmp_path)
    save_preset(client, name)


# --- one write path on one app, driven once ------------------------------------

Records = list[dict[str, Any]]


class Scene(NamedTuple):
    """What one write path left in the audit log of an app of its own: the records its measured step wrote, and the
    whole file once it was done."""

    written: Records
    log_text: str


#: One thing done to an app: the REST client and the directory every store of the app lives in.
Drive = Callable[[TestClient, Path], None]


def step(audit_log: Path, drive: Callable[[], None]) -> Records:
    """The records ``drive`` wrote to the log."""
    mark = len(records(audit_log))
    drive()
    return records(audit_log)[mark:]


def latest(written: Records, event: str) -> dict[str, Any]:
    """The newest of the step's records of that event, or an empty one if none came."""
    matching = [record for record in written if record.get("event") == event]
    return matching[-1] if matching else {}


def events_of(written: Records) -> list[str]:
    return [str(record.get("event")) for record in written]


def play(root: Path, measured: Drive, before: Drive | None = None) -> Scene:
    """Drive ``before`` and then ``measured`` on an app of its own on the fake 8088 daemon, close the app, and keep
    what ``measured`` wrote to the audit log and the whole file."""
    with audit_rig(root) as rig:
        if before is not None:
            before(rig.client, root)
        written = step(rig.audit_log, lambda: measured(rig.client, root))
        log_text = rig.audit_log.read_text(encoding="utf-8")
    return Scene(written, log_text)


def apply_title(title: str) -> Drive:
    """Stage ``title`` on the http lane and apply it."""

    def drive(client: TestClient, _root: Path) -> None:
        stage_title(client, title)
        client.post("/api/config/apply")

    return drive


def profile_save(name: str, *rows: dict[str, str]) -> Drive:
    """Save the matrix profile ``name`` with ``rows`` by a staged apply."""

    def drive(client: TestClient, _root: Path) -> None:
        apply_profile_save(client, name, *rows)

    return drive


def profile_delete(client: TestClient, _root: Path) -> None:
    """Save the matrix profile ``Crossfeed EQ`` and delete it again."""
    apply_profile_save(client, "Crossfeed EQ", ROW0)
    delete_payload = json.dumps({"name": "Crossfeed EQ", "presets": []})
    client.post("/api/config/stage", json={"http": {"matrix_profile_delete": delete_payload}})
    client.post("/api/config/apply")


def preset_switch(client: TestClient, _root: Path) -> None:
    """Save the preset ``Kept`` and switch to it."""
    save_preset(client, "Kept")
    client.post("/api/config/apply", json={"switch_to": "Kept"})


class Applied(NamedTuple):
    """An apply on an app of its own: the title it staged, whether the daemon takes that title, what it left."""

    title: str
    taken: bool
    scene: Scene


class Saved(NamedTuple):
    """A profile save on an app of its own: whether the daemon already held the name, and what the save left."""

    replaces: bool
    scene: Scene


#: The title the fake daemon takes, and the one it refuses with a 200 on restore.
TAKEN, REFUSED = "Renamed", "REJECT"


@pytest.fixture(scope="module", params=[(TAKEN, True), (REFUSED, False)], ids=["lands", "refused"])
def applied(request: pytest.FixtureRequest, tmp_path_factory: pytest.TempPathFactory) -> Applied:
    """An apply of a title the daemon takes, and one of a title it refuses, each driven once for the module."""
    title, taken = request.param
    return Applied(title, taken, play(tmp_path_factory.mktemp("apply"), apply_title(title)))


@pytest.fixture(scope="module", params=[True, False], ids=["same", "new"])
def profile_saved(request: pytest.FixtureRequest, tmp_path_factory: pytest.TempPathFactory) -> Saved:
    """A profile saved under the name the daemon holds it by, and under a name it holds none of, each driven once for
    the module."""
    root = tmp_path_factory.mktemp("profile-save")
    if request.param:
        scene = play(root, profile_save("Crossfeed EQ", ROW0, ROW1), profile_save("Crossfeed EQ", ROW0))
        return Saved(replaces=True, scene=scene)
    return Saved(replaces=False, scene=play(root, profile_save("Brand New", ROW0, ROW1)))


@pytest.fixture(scope="module")
def profile_deleted(tmp_path_factory: pytest.TempPathFactory) -> Scene:
    """A matrix profile saved and deleted again, driven once for the module."""
    return play(tmp_path_factory.mktemp("profile-delete"), profile_delete)


@pytest.fixture(scope="module")
def profile_saved_new(tmp_path_factory: pytest.TempPathFactory) -> Scene:
    """A matrix profile saved under a name the daemon holds none of, driven once for the module."""
    return play(tmp_path_factory.mktemp("profile-new"), profile_save("Brand New", ROW0, ROW1))


@pytest.fixture(scope="module")
def profile_saved_again(tmp_path_factory: pytest.TempPathFactory) -> Scene:
    """A matrix profile saved a second time under the name the daemon holds it by, driven once for the module."""
    return play(
        tmp_path_factory.mktemp("profile-same"),
        profile_save("Crossfeed EQ", ROW0, ROW1),
        profile_save("Crossfeed EQ", ROW0),
    )


@pytest.fixture(scope="module")
def preset_switched(tmp_path_factory: pytest.TempPathFactory) -> Scene:
    """A preset saved and switched to, driven once for the module."""
    return play(tmp_path_factory.mktemp("preset-switch"), preset_switch)


# --- the log is off unless asked for -----------------------------------------


@pytest.mark.parametrize(
    ("client_fixture", "expected"),
    [("unlogged_client", []), ("audit_client", ["audit.jsonl"])],
    ids=["unset", "configured"],
)
def test_an_unset_debug_log_writes_no_audit_file_but_a_configured_one_does(
    request: pytest.FixtureRequest, tmp_path: Path, client_fixture: str, expected: list[str]
) -> None:
    # a full stage-then-apply cycle leaves the app's own directories carrying
    # nothing but the artifacts it legitimately owns — checked by what is there
    # rather than by a name a log would have to be unlucky enough to use
    client: TestClient = request.getfixturevalue(client_fixture)
    stage_title(client)
    client.post("/api/config/apply")
    assert stray_files(tmp_path) == expected


# --- staging ------------------------------------------------------------------


def test_the_stage_record_carries_the_staged_http_value(audit_client: TestClient, audit_log: Path) -> None:
    # the value, not just the field name: a log of names with no payload cannot
    # answer what the user actually asked the daemon to do
    stage_title(audit_client, "Renamed")
    assert last(audit_log, "stage")["http"]["title"] == "Renamed"


# --- discard ------------------------------------------------------------------


def test_the_discard_record_carries_the_http_value_it_destroyed(audit_client: TestClient, audit_log: Path) -> None:
    # the discard is the one operation whose whole effect is to make the buffer
    # unreadable, so the record is the only surviving copy of what was thrown
    # away — which means the value, not merely the field name
    stage_title(audit_client, "Abandoned")
    audit_client.delete("/api/config/pending")
    assert last(audit_log, "discard")["http"]["title"] == "Abandoned"


# --- apply --------------------------------------------------------------------


def test_the_apply_record_carries_the_staged_value_the_apply_itself_cleared(
    audit_client: TestClient, audit_log: Path
) -> None:
    # THE forensic case. A successful apply empties the pending buffer, so a
    # record built from the buffer after the apply ran would carry nothing; the
    # staged value can only appear here if the record was captured at entry —
    # and it is the value that says what the daemon was asked to become.
    stage_title(audit_client, "Renamed")
    audit_client.post("/api/config/apply")
    assert last(audit_log, "apply")["http"]["title"] == "Renamed"


def test_the_apply_record_names_the_preset_the_apply_switched_to(preset_switched: Scene) -> None:
    # switching preset is the write with the largest blast radius — the whole
    # config changes — so which preset was loaded belongs in the same record
    assert latest(preset_switched.written, "apply")["switch_to"] == "Kept"


# --- the apply that did not work: the reason anyone opens this file ------------
#
# The fake daemon refuses the literal value "REJECT" on restore while still
# answering HTTP 200 (fake_http, the 6.0.4 contract), so the apply comes back
# not-applied without an exception — the soft failure the log has to explain.


def test_an_apply_records_the_outcome_as_ok_when_it_lands_and_not_ok_when_refused(applied: Applied) -> None:
    assert latest(applied.scene.written, "apply")["ok"] is applied.taken


def test_an_apply_records_the_staged_payload_whether_the_daemon_takes_it_or_refuses_it(applied: Applied) -> None:
    # a record that only carries the failure and not the payload leaves the
    # reader knowing an apply broke and nothing about what it tried to do
    assert latest(applied.scene.written, "apply")["http"]["title"] == applied.title


# --- matrix profile writes ----------------------------------------------------


def test_the_profile_write_record_names_the_saved_profile(audit_client: TestClient, audit_log: Path) -> None:
    apply_profile_save(audit_client, "Crossfeed EQ", ROW0, ROW1)
    assert last(audit_log, "profile.write")["name"] == "Crossfeed EQ"


def test_a_profile_save_records_whether_it_replaced_an_existing_name(profile_saved: Saved) -> None:
    assert latest(profile_saved.scene.written, "profile.write")["replaced"] is profile_saved.replaces


# --- preset writes, by what triggered them ------------------------------------


def test_an_explicit_preset_save_records_the_save_trigger(audit_client: TestClient, audit_log: Path) -> None:
    save_preset(audit_client, "Studio")
    assert last(audit_log, "preset.write")["trigger"] == "save"


def test_a_profile_fanout_into_a_stored_preset_records_the_fanout_trigger(
    audit_client: TestClient, audit_log: Path, tmp_path: Path
) -> None:
    seed_preset(tmp_path)
    apply_profile_save(audit_client, "Crossfeed EQ", ROW0, presets=["Office"])
    assert last(audit_log, "preset.write")["trigger"] == "fanout"


# --- the other write paths, one wiring case each ------------------------------


def test_an_applied_profile_delete_appends_a_profile_delete_record(profile_deleted: Scene) -> None:
    # destructive and silent: a profile the user cannot find afterwards is only
    # explainable if the deletion left a record
    assert "profile.delete" in events_of(profile_deleted.written)


def test_deleting_a_stored_preset_appends_a_preset_delete_record(
    audit_client: TestClient, audit_log: Path, tmp_path: Path
) -> None:
    # an import replaces the whole preset store, deleting each preset the archive does not carry
    save_preset(audit_client, "Doomed")
    import_preset_store(audit_client, tmp_path)
    assert "preset.delete" in events(audit_log)


def test_loading_a_preset_appends_a_preset_load_record(preset_switched: Scene) -> None:
    assert "preset.load" in events_of(preset_switched.written)


def test_switching_the_active_preset_appends_an_active_set_record(preset_switched: Scene) -> None:
    assert "active.set" in events_of(preset_switched.written)


def test_uploading_a_settings_archive_appends_a_restore_upload_record(
    audit_client: TestClient, audit_log: Path
) -> None:
    # the biggest blast radius in the app: one upload replaces the whole config
    archive = audit_client.get("/api/backup").content
    audit_client.post("/api/restore", files={"cfgfile": ("settings.zip", archive, "application/zip")})
    assert "restore.upload" in events(audit_log)


# --- what must never be in the file ------------------------------------------


def test_the_audit_log_never_carries_the_daemon_credential_after_an_apply(applied: Applied) -> None:
    assert CREDENTIAL not in applied.scene.log_text


def test_the_audit_log_never_carries_the_daemon_credential_after_a_profile_save(profile_saved: Saved) -> None:
    assert CREDENTIAL not in profile_saved.scene.log_text


def test_the_audit_log_never_carries_the_daemon_credential_after_a_profile_delete(profile_deleted: Scene) -> None:
    assert CREDENTIAL not in profile_deleted.log_text


def test_the_audit_log_never_carries_the_daemon_credential_after_a_preset_save_and_switch(
    preset_switched: Scene,
) -> None:
    assert CREDENTIAL not in preset_switched.log_text


def test_the_audit_log_never_carries_the_daemon_credential_after_a_state_import_and_a_preset_save(
    audit_client: TestClient, audit_log: Path, tmp_path: Path
) -> None:
    import_preset_store_then_save(audit_client, tmp_path)
    assert CREDENTIAL not in audit_log.read_text(encoding="utf-8")


def test_the_audit_log_never_carries_the_daemon_credential_after_a_profile_fanout_into_a_stored_preset(
    audit_client: TestClient, audit_log: Path, tmp_path: Path
) -> None:
    seed_preset(tmp_path)
    apply_profile_save(audit_client, "Crossfeed EQ", ROW0, presets=["Office"])
    assert CREDENTIAL not in audit_log.read_text(encoding="utf-8")


def test_the_audit_log_never_carries_the_daemon_credential_after_a_stage_and_a_discard(
    audit_client: TestClient, audit_log: Path
) -> None:
    stage_title(audit_client, "Discarded")
    audit_client.delete("/api/config/pending")
    assert CREDENTIAL not in audit_log.read_text(encoding="utf-8")
