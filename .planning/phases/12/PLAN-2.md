---
phase: 12
plan: 2
depends_on: [1]
requirements:
  - STAT-01
files:
  - hqptuner/presets/store/presets.py
  - hqptuner/audit.py
  - .filepawl.toml
  - tests/presets/stores/test_presetstore.py
  - hqptuner/presets/store/live.py
  - tests/presets/stores/test_live_preset_stations.py
  - hqptuner/presets/store/matrixmode.py
  - tests/presets/stores/test_matrix_mode_store.py
  - hqptuner/presets/store/autopilot.py
  - tests/presets/stores/test_autopilot_preset_states_kept.py
  - hqptuner/presets/stationops.py
  - tests/presets/test_station_rename.py
  - docs/spec/state.md
---

# Phase 12: Station builder - Plan 2: Rename carries everything

## Goal

A user can build a station from scratch in the Station builder, change one, and delete one, as `docs/spec/faceplate.md` "Station builder" describes it. This plan gives the backend a station rename that moves the station and every record under its name to the new name, so Plan 3's save can change a saved station's Name.

## Must be true when done

- Renaming a saved station leaves its settings, snapshots, listening mode, auto-pilot record and matrix profiles under the new name, and none of them under the old one.
- Renaming the loaded station keeps it loaded under the new name, with no restore and no restart from the rename itself.
- After a rename the daemon's profile list holds no mirror under the old name, so the old name does not come back on the next start.
- `docs/spec/state.md` names Rename as a preset operation.

## Context

- Locked: D-04 (rename carries everything D-03 lists, nothing stays under the old name), D-03 (the record list).
- Builds on Plan 1's `hqptuner/presets/stationops.py` (the delete) and the stores' drop methods Plan 1 added; follow the same store patterns (`_write`, `_save`, name validation, audit through `AuditLog`).
- A station has no description (Plan 1 Notes): descriptions belong to matrix profiles, by profile name, so a station rename touches none.
- Renaming onto a name the store already holds is the overwrite the builder asks about first (`model/builders/builder.js` `savePlan` answers `ask`); once confirmed, the station already under that name is deleted with Plan 1's delete before the move, so nothing of it survives under the new name.
- Out of scope: the save route and the builder's Name editing (Plan 3); any `CHANGELOG.md` entry.
- Every gate goes through `scripts/gate.sh`; `make check` pins most of the 18 cores for a few minutes.

## Tasks

### Task 1: The preset store renames a station

- **Files:** hqptuner/presets/store/presets.py, hqptuner/audit.py, tests/presets/stores/test_presetstore.py
- **Reads:** hqptuner/presets/store/presets.py#PresetStore, hqptuner/presets/store/presets.py#canonical_name, hqptuner/audit.py#AuditLog, tests/support/audit_records.py, tests/presets/stores/test_presetstore.py, tests/presets/stores/test_first_save_name_outcomes.py
- **Decisions:** D-04
- **Pins:** tests/presets/stores/test_presetstore.py, tests/presets/stores/test_first_save_name_outcomes.py
- **Action:** Tests first, run red. Behavior: `PresetStore` can rename a stored station: afterwards the new name reads the old name's bytes, the old name is not stored, the listing shows the new name and not the old, and when the renamed station was the active one the active pointer names the new name. The new name takes the first-save name rule (`save_name`); an absent old name raises `PresetNotFoundError`; a new name the store already holds raises the store's own error (the caller deletes it first, Context). Audit the rename through the store's `AuditLog` so "which name did this file have" is answerable: add a rename record beside `preset_delete` in `audit.py`, in its style, naming both names and whether the station was active (`tests/support/audit_records.py` reads records back for the test). `audit.py` sits at filepawl's 400-line watch line, so run `filepawl accept` when filepawl prints it.
- **Verify:** `scripts/gate.sh .venv/bin/pytest -m "not live" -q tests/presets/stores/test_presetstore.py` prints `exit=0`, and the new tests fail against the pre-change `presets.py`. Testing scope: bytes under the new name, old name gone, listing, pointer followed when active and untouched when not, the three refusals, the audit record naming both names; stop there.

### Task 2: The live-snapshot book moves a station's shelf

- **Files:** hqptuner/presets/store/live.py, tests/presets/stores/test_live_preset_stations.py
- **Reads:** hqptuner/presets/store/live.py#LivePresetStore, tests/presets/stores/test_live_preset_stations.py
- **Decisions:** D-04
- **Pins:** tests/presets/stores/test_live_preset_stations.py
- **Action:** Tests first, run red. Behavior: the live-snapshot store moves every snapshot a station holds to a new station name in one write, the old station then holding none and every other station untouched; moving a station that holds none is a no-op. The move does not check the new name against the preset store's names (`_known`), because the rename op calls it after the preset store has moved, and before that the new name is not yet a station.
- **Verify:** `scripts/gate.sh .venv/bin/pytest -m "not live" -q tests/presets/stores/test_live_preset_stations.py` prints `exit=0`, and the new tests fail against Plan 1's `live.py`. Testing scope: records under the new name, none under the old, others intact, empty a no-op; stop there.

### Task 3: The listening-mode store moves a station's entry

- **Files:** hqptuner/presets/store/matrixmode.py, tests/presets/stores/test_matrix_mode_store.py
- **Reads:** hqptuner/presets/store/matrixmode.py#MatrixModeStore
- **Decisions:** D-04
- **Pins:** tests/presets/stores/test_matrix_mode_store.py
- **Action:** Tests first, run red. Behavior: `MatrixModeStore` moves one station's listening mode to a new name, leaving no entry under the old name and every other entry as it was; an absent entry moves nothing.
- **Verify:** `scripts/gate.sh .venv/bin/pytest -m "not live" -q tests/presets/stores/test_matrix_mode_store.py` prints `exit=0`, and the new tests fail against Plan 1's file. Testing scope: moved, old gone, others kept, absent a no-op; stop there.

### Task 4: The auto-pilot store moves a station's record

- **Files:** hqptuner/presets/store/autopilot.py, tests/presets/stores/test_autopilot_preset_states_kept.py
- **Reads:** hqptuner/presets/store/autopilot.py#AutopilotStore
- **Decisions:** D-04
- **Pins:** tests/presets/stores/test_autopilot_preset_states_kept.py
- **Action:** Tests first, run red. Behavior: `AutopilotStore` moves the record one station carries to a new name, so `for_preset` of the new name answers what the old name did and the old name reads as never saved; the global switch and the other records stay.
- **Verify:** `scripts/gate.sh .venv/bin/pytest -m "not live" -q tests/presets/stores/test_autopilot_preset_states_kept.py` prints `exit=0`, and the new tests fail against Plan 1's file. Testing scope: moved, old gone, switch and others kept; stop there.

### Task 5: Renaming a station moves every record under its name

- **Files:** hqptuner/presets/stationops.py, tests/presets/test_station_rename.py
- **Reads:** hqptuner/presets/stationops.py, hqptuner/presets/presetops.py#PresetOps, hqptuner/presets/presetlane.py#migrate_once, hqptuner/conf/presetzip.py#restore_zip_with_working, tests/presets/test_station_delete.py, tests/support/fake_http.py
- **Decisions:** D-04, D-03
- **Action:** Tests first, against `tests/support/fake_http.py`, run red. Behavior: renaming a saved station moves its store file (Task 1), its snapshots (Task 2), its listening mode (Task 3) and its auto-pilot record (Task 4) to the new name, its matrix profiles riding inside the file; afterwards nothing of it reads under the old name and a station saved under the old name starts empty. The daemon's mirror under the old name is deleted first, the way Plan 1's delete removes it and for the same reason (`presetlane.migrate_once` would bring the old name back), and the new name's mirror rides the next restore that happens anyway, as `docs/spec/state.md` says a save's mirror does. Renaming onto a held name deletes that station first with Plan 1's delete (Context). Renaming the loaded station sends no restore and no restart; the active pointer follows (Task 1). A daemon failure on the mirror raises before anything local moves. Same name in, nothing changes. Add it beside the delete in `stationops.py`.
- **Verify:** `scripts/gate.sh .venv/bin/pytest -m "not live" -q tests/presets/test_station_rename.py` prints `exit=0`, and the file fails at Plan 1's tree (no rename exists). Testing scope: each record under the new name and none under the old, the old mirror gone from the fake's archive, no restore sent to the fake for the loaded station, onto-a-held-name leaving nothing of the replaced station, a mirror failure moving nothing; the stores' own moves are Tasks 1-4's; stop there.

### Task 6: `docs/spec/state.md` names Rename

- **Files:** docs/spec/state.md
- **Reads:** docs/spec/state.md
- **Decisions:** D-04
- **Action:** In `docs/spec/state.md` "Preset operations", add a Rename bullet: what moves (the file, the snapshots, the listening mode, the auto-pilot record, the profiles inside the file), the old mirror deleted first and why, the new mirror riding the next restore, the loaded station staying loaded with no restart, and a rename onto a held name deleting that station first. Change "Five operations" to the new count. Soft-wrapped, written with Edit, no em dashes.
- **Verify:** `grep -n "Rename" docs/spec/state.md` finds the bullet, absent at the base; `scripts/gate.sh .venv/bin/python .claude/hooks/md-softwrap.py --check docs/spec/state.md` prints `exit=0`; `scripts/gate.sh .venv/bin/python scripts/gates/check_docs.py .` prints `exit=0`. Testing scope: docs only.
