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
from audit_scenes import Scenes, audit_rig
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


# --- one run on one app, driven once ------------------------------------------

Records = list[dict[str, Any]]


class Played(NamedTuple):
    """What each step of one run on one app wrote to its audit log, and the whole file at the end."""

    landed_apply: Records
    refused_apply: Records
    profile_delete: Records
    profile_save_of_a_new_name: Records
    profile_save_of_the_same_name: Records
    preset_switch: Records
    log_text: str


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


def play(root: Path) -> Played:
    """Drive one app on the fake 8088 daemon through an apply that lands, one the daemon refuses, a matrix profile
    deleted and saved twice, and a preset saved and switched to; then every write path once more, the state import
    included, which is the whole run the credential case reads the file of. The pending buffer is empty at the start of
    each step, and no preset is stored at the start of the one that saves and switches to one."""
    with audit_rig(root) as rig:
        client, audit_log = rig.client, rig.audit_log

        def apply_title(title: str) -> Callable[[], None]:
            def drive() -> None:
                stage_title(client, title)
                client.post("/api/config/apply")

            return drive

        def discard() -> None:
            client.delete("/api/config/pending")

        def profile_delete() -> None:
            apply_profile_save(client, "Crossfeed EQ", ROW0)
            delete_payload = json.dumps({"name": "Crossfeed EQ", "presets": []})
            client.post("/api/config/stage", json={"http": {"matrix_profile_delete": delete_payload}})
            client.post("/api/config/apply")

        def preset_switch() -> None:
            save_preset(client, "Kept")
            client.post("/api/config/apply", json={"switch_to": "Kept"})

        landed_apply = step(audit_log, apply_title("Renamed"))
        refused_apply = step(audit_log, apply_title("REJECT"))
        discard()
        profile_deleted = step(audit_log, profile_delete)
        apply_profile_save(client, "Crossfeed EQ", ROW0)
        new_name = step(audit_log, lambda: apply_profile_save(client, "Brand New", ROW0, ROW1))
        same_name = step(audit_log, lambda: apply_profile_save(client, "Crossfeed EQ", ROW0, ROW1))
        preset_switched = step(audit_log, preset_switch)
        # the import replaces the preset store, which would drop the preset seeded after it
        import_preset_store_then_save(client, root)
        seed_preset(root)
        apply_title("Renamed")()
        apply_profile_save(client, "Crossfeed EQ", ROW0, presets=["Office"])
        stage_title(client, "Discarded")
        discard()
        log_text = audit_log.read_text(encoding="utf-8")
    return Played(landed_apply, refused_apply, profile_deleted, new_name, same_name, preset_switched, log_text)


@pytest.fixture
def played(scenes: Scenes) -> Played:
    """The one run, driven once for the whole process and read by every case that names it."""
    return scenes.of(Path(__file__).name, Played, play)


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


def test_the_apply_record_names_the_preset_the_apply_switched_to(played: Played) -> None:
    # switching preset is the write with the largest blast radius — the whole
    # config changes — so which preset was loaded belongs in the same record
    assert latest(played.preset_switch, "apply")["switch_to"] == "Kept"


# --- the apply that did not work: the reason anyone opens this file ------------
#
# The fake daemon refuses the literal value "REJECT" on restore while still
# answering HTTP 200 (fake_http, the 6.0.4 contract), so the apply comes back
# not-applied without an exception — the soft failure the log has to explain.


@pytest.mark.parametrize("expected", [True, False], ids=["lands", "refused"])
def test_an_apply_records_the_outcome_as_ok_when_it_lands_and_not_ok_when_refused(
    played: Played, *, expected: bool
) -> None:
    written = played.landed_apply if expected else played.refused_apply
    assert latest(written, "apply")["ok"] is expected


def test_a_refused_apply_still_records_the_staged_payload(played: Played) -> None:
    # a record that only carries the failure and not the payload leaves the
    # reader knowing an apply broke and nothing about what it tried to do
    assert latest(played.refused_apply, "apply")["http"]["title"] == "REJECT"


# --- matrix profile writes ----------------------------------------------------


def test_the_profile_write_record_names_the_saved_profile(audit_client: TestClient, audit_log: Path) -> None:
    apply_profile_save(audit_client, "Crossfeed EQ", ROW0, ROW1)
    assert last(audit_log, "profile.write")["name"] == "Crossfeed EQ"


@pytest.mark.parametrize("expected", [True, False], ids=["same", "new"])
def test_a_profile_save_records_whether_it_replaced_an_existing_name(played: Played, *, expected: bool) -> None:
    written = played.profile_save_of_the_same_name if expected else played.profile_save_of_a_new_name
    assert latest(written, "profile.write")["replaced"] is expected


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


def test_an_applied_profile_delete_appends_a_profile_delete_record(played: Played) -> None:
    # destructive and silent: a profile the user cannot find afterwards is only
    # explainable if the deletion left a record
    assert "profile.delete" in events_of(played.profile_delete)


def test_deleting_a_stored_preset_appends_a_preset_delete_record(
    audit_client: TestClient, audit_log: Path, tmp_path: Path
) -> None:
    # an import replaces the whole preset store, deleting each preset the archive does not carry
    save_preset(audit_client, "Doomed")
    import_preset_store(audit_client, tmp_path)
    assert "preset.delete" in events(audit_log)


def test_loading_a_preset_appends_a_preset_load_record(played: Played) -> None:
    assert "preset.load" in events_of(played.preset_switch)


def test_switching_the_active_preset_appends_an_active_set_record(played: Played) -> None:
    assert "active.set" in events_of(played.preset_switch)


def test_uploading_a_settings_archive_appends_a_restore_upload_record(
    audit_client: TestClient, audit_log: Path
) -> None:
    # the biggest blast radius in the app: one upload replaces the whole config
    archive = audit_client.get("/api/backup").content
    audit_client.post("/api/restore", files={"cfgfile": ("settings.zip", archive, "application/zip")})
    assert "restore.upload" in events(audit_log)


# --- what must never be in the file ------------------------------------------


def test_the_audit_log_never_carries_the_daemon_credential(played: Played) -> None:
    # every write path this file covers, through one app, then the whole file
    assert CREDENTIAL not in played.log_text
