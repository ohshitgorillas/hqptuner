---
phase: 12
plan: 1
requirements:
  - STAT-02
files:
  - hqptuner/presets/store/live.py
  - tests/presets/stores/test_live_preset_stations.py
  - hqptuner/presets/store/matrixmode.py
  - tests/presets/stores/test_matrix_mode_store.py
  - hqptuner/presets/store/autopilot.py
  - tests/presets/stores/test_autopilot_preset_states_kept.py
  - hqptuner/presets/stationops.py
  - tests/presets/test_station_delete.py
  - hqptuner/api/routes/stations.py
  - hqptuner/api/factory.py
  - tests/api/test_station_routes.py
  - tests/api/errors/test_unserved_routes_gone.py
  - docs/spec/openapi.json
  - hqptuner/static/lib/api.js
  - hqptuner/static/store/faceplate/builders/station.js
  - hqptuner/static/store/faceplate/builders/station-data.js
  - tests/js/store/faceplate-builders/station.test.js
  - hqptuner/static/components/faceplate/builders/StationBuilder.js
  - hqptuner/static/components/faceplate/builders/StationOverview.js
  - hqptuner/static/app.js
  - hqptuner/static/css/builder.css
  - tests/js/components/faceplate-builders/station.test.js
  - docs/spec/state.md
  - docs/spec/api.md
---

# Phase 12: Station builder - Plan 1: Delete a station

## Goal

A user can build a station from scratch in the Station builder, change one, and delete one, as `docs/spec/faceplate.md` "Station builder" describes it. This plan is the tracer: the header's Station builder opens a real body on its Overview, with the station picker, and Delete removes a station end to end, every record under its name included.

## Must be true when done

- Tapping the header's Station builder shows the builder's body on its Overview, with a Station picker listing every saved station plus New station, opened on the loaded station.
- With a station other than the loaded one picked, Delete is offered; for the loaded station it is not shown at all.
- After Delete is confirmed, the station is gone from the header's station picker and from the builder's picker.
- A station saved later under the deleted name starts empty: no snapshots, no listening mode, no auto-pilot record and no matrix profile under that name, and the daemon's own profile list no longer holds its mirror.
- `DELETE /api/preset/{name}` is served, and `docs/spec/state.md`, `docs/spec/api.md` and `docs/spec/openapi.json` say what it does.

## Context

- Locked: D-03 (delete takes everything), D-09 (the delete route is served again), D-10 (no Delete on the loaded station), D-06 (the builder works on its own copy, never the pending buffer), D-17 (the `station` body in the Profile builder's grammar on `model/builders/builder.js`), D-19 (agent copy marked DRAFT).
- Patterns: `hqptuner/presets/store/presets.py` `PresetStore.delete`; `hqptuner/presets/presetops.py` `PresetOps` (the stores keyed by station); `hqptuner/static/components/faceplate/builders/ProfileBuilder.js` and `ProfileOverview.js` for the body, rail, picker and confirm line; `hqptuner/static/store/faceplate/builders/shell.js` for the confirm line.
- Server answer for a stale client asking to delete the loaded station (the flagged assumption left to the planner): the delete proceeds, the active pointer clears as `PresetStore.delete` already does, and the engine keeps running exactly what it runs, unattributed, the way `presetlane.unload` describes "(no preset)". No 409: the CLAUDE.md rule "User actions always proceed" forbids it.
- Out of scope: save, rename, the steps, the checks (later plans); any `CHANGELOG.md` entry; any idle gate.
- Every gate goes through `scripts/gate.sh`. `make check` pins most of the 18 cores for a few minutes; say so before each run.

## Tasks

### Task 1: The live-snapshot book drops a station's shelf

- **Files:** hqptuner/presets/store/live.py, tests/presets/stores/test_live_preset_stations.py
- **Reads:** hqptuner/presets/store/live.py#LivePresetStore, tests/presets/stores/test_live_preset_stations.py, docs/spec/testing.md
- **Decisions:** D-03
- **Pins:** tests/presets/stores/test_live_preset_stations.py, tests/presets/stores/test_live_preset_store.py
- **Action:** Tests first, run red. Behavior: the live-snapshot store can drop every snapshot one station holds in one write, leaving every other station's snapshots (the default station `""` included) exactly as they were; dropping a station that holds none changes nothing and raises nothing. Add the method to `LivePresetStore`, writing through `_write` so the schema guard holds. Do not touch `delete` (one record from one station), which the Snapshot builder uses.
- **Verify:** `scripts/gate.sh .venv/bin/pytest -m "not live" -q tests/presets/stores/test_live_preset_stations.py` prints `exit=0`, and the new tests fail against the pre-change `live.py` (tests kept). Testing scope: the outcomes are the dropped station empty, the others intact, and an empty station a no-op; per-record delete is already covered by `test_deleting_a_record_from_one_station_leaves_it_under_another`; stop there.

### Task 2: The listening-mode store drops a station's entry

- **Files:** hqptuner/presets/store/matrixmode.py, tests/presets/stores/test_matrix_mode_store.py
- **Reads:** hqptuner/presets/store/matrixmode.py#MatrixModeStore, tests/presets/stores/test_matrix_mode_store.py
- **Decisions:** D-03
- **Pins:** tests/presets/stores/test_matrix_mode_store.py
- **Action:** Tests first, run red. Behavior: `MatrixModeStore` can remove the listening mode stored for one station, leaving every other station's mode; removing a station with no entry changes nothing and raises nothing. Validate the name the way `write` does and write through `_save`.
- **Verify:** `scripts/gate.sh .venv/bin/pytest -m "not live" -q tests/presets/stores/test_matrix_mode_store.py` prints `exit=0`, and the new tests fail against the pre-change file. Testing scope: removed entry gone, others kept, absent entry a no-op; stop there.

### Task 3: The auto-pilot store drops a station's record

- **Files:** hqptuner/presets/store/autopilot.py, tests/presets/stores/test_autopilot_preset_states_kept.py
- **Reads:** hqptuner/presets/store/autopilot.py#AutopilotStore
- **Decisions:** D-03
- **Pins:** tests/presets/stores/test_autopilot_preset_states_kept.py
- **Action:** Tests first, run red. Behavior: `AutopilotStore` can remove the auto-pilot record one station carries, so `for_preset` of that name reads as a station never saved, while the global switch and every other station's record stay as they were; removing an absent record is a no-op.
- **Verify:** `scripts/gate.sh .venv/bin/pytest -m "not live" -q tests/presets/stores/test_autopilot_preset_states_kept.py` prints `exit=0`, and the new tests fail against the pre-change file. Testing scope: the record gone, the switch and the other records kept, absent a no-op; stop there.

### Task 4: Deleting a station takes every record under its name

- **Files:** hqptuner/presets/stationops.py, tests/presets/test_station_delete.py
- **Reads:** hqptuner/presets/store/presets.py#PresetStore, hqptuner/presets/presetops.py#PresetOps, hqptuner/presets/presetlane.py#migrate_once, hqptuner/presets/presetlane.py#unload, hqptuner/presets/store/descriptions.py#DescriptionStore, hqptuner/conf/httpconf.py#HttpConfigClient, hqptuner/conf/presetzip.py#snapshot_members, hqptuner/presets/__init__.py#PresetManager, scripts/probes/probe_profile_name_charset.py, tests/support/fake_http.py, docs/spec/state.md
- **Decisions:** D-03, D-10
- **Action:** Tests first, against the wire-speaking fake daemon in `tests/support/fake_http.py`, run red. Behavior: deleting a saved station removes, in one operation, the daemon's `data/cfgs/<name>.xml` mirror, the station's store file, its snapshots (Task 1), its listening mode (Task 2), its auto-pilot record (Task 3), its matrix profile membership (which lives in the station's own XML and goes with the file), and the description of every matrix profile that this station holds and no other stored station holds; afterwards a station saved under the same name reads none of them. Order: the mirror first, through `HttpConfigClient.post_profile("delete", ...)` with the field `scripts/probes/probe_profile_name_charset.py` uses, only when the daemon's archive holds that mirror (`presetzip.snapshot_members` on a backup), confirmed gone by a second archive read; a daemon failure there raises and changes nothing local. The mirror goes first because `presetlane.migrate_once` imports any daemon mirror the store lacks, so a mirror left behind brings the deleted station back on the next start. Before writing, look up `profile/delete` with the hqpdoc tools (`hqp_find`) and state in a docstring whether the daemon documents a restart for it. Descriptions are keyed by matrix profile name, not by station (`DescriptionStore` docstring), so "its description" is read as the descriptions only this station's profiles carry; remove each with `DescriptionStore.write(name, "")`, taking the store as a parameter the way `presets/archive.py` takes it. Deleting the loaded station proceeds the same way: the active pointer clears (`PresetStore.delete` already does it), nothing is restored and the engine keeps running. An absent station raises the store's own `PresetNotFoundError`. Put the operation in the new module `hqptuner/presets/stationops.py` (presets layer, absolute imports, `lint-imports` clean).
- **Verify:** `scripts/gate.sh .venv/bin/pytest -m "not live" -q tests/presets/test_station_delete.py` prints `exit=0`, and the file fails at the base commit since the module does not exist. Testing scope: one test per outcome of the delete (mirror gone from the fake daemon's archive, store file gone, snapshots, mode and auto-pilot record gone, a profile description held only here gone, a description a second station's profile shares kept, the loaded station's delete clearing the pointer with no restore sent to the fake, a daemon failure on the mirror leaving every local record in place); the stores' own drops are Tasks 1-3's; stop there.

### Task 5: `DELETE /api/preset/{name}` is served

- **Files:** hqptuner/api/routes/stations.py, hqptuner/api/factory.py, tests/api/test_station_routes.py, tests/api/errors/test_unserved_routes_gone.py, docs/spec/openapi.json
- **Reads:** hqptuner/api/routes/config.py#preset, hqptuner/api/routes/livepreset.py#delete_live_preset, hqptuner/api/deps.py#preset_refusals, hqptuner/api/deps.py#descriptions_of, hqptuner/api/factory.py, tests/api/errors/test_unserved_routes_gone.py, scripts/gates/check_openapi.py, scripts/fuzz/fuzzgen.py#classify
- **Decisions:** D-09, D-03
- **Pins:** tests/api/errors/test_unserved_routes_gone.py, tests/api/test_api_routes.py
- **Action:** Tests first, run red. Behavior: `DELETE /api/preset/{name}` runs Task 4's delete and answers 200 naming the deleted station; an unknown name answers `not_found`; an invalid name answers `name_invalid`; a daemon failure answers with the refusal the config routes use for a failed daemon call; the loaded station is deleted like any other (Context). Change `tests/api/errors/test_unserved_routes_gone.py` as the planned change of behavior D-09 names: drop the `DELETE-preset` case from `METHODS_GONE` and fix its module docstring, keeping the `GET-autopilot` case and the `GET /api/preset/{name}` route untouched. Mount the handler in a new router `hqptuner/api/routes/stations.py`, included in `factory.py`; the `{name:path}` convertor as `config.py` `preset` uses it. Accept the OpenAPI snapshot with `scripts/gates/check_openapi.py --write`. `fuzzgen.classify` already treats an unlisted non-GET route as `never`, so the fuzzer needs no edit.
- **Verify:** `scripts/gate.sh .venv/bin/pytest -m "not live" -q tests/api/test_station_routes.py tests/api/errors/test_unserved_routes_gone.py` prints `exit=0`; the new route tests fail at the base commit (the route answers `method_not_allowed`); `scripts/gate.sh .venv/bin/python scripts/gates/check_openapi.py` prints `exit=0`. Testing scope: the route's three answers (deleted, not found, daemon failure) at REST; what the delete removes is Task 4's; stop there.

### Task 6: The builder's store opens on the loaded station and deletes another

- **Files:** hqptuner/static/lib/api.js, hqptuner/static/store/faceplate/builders/station.js, hqptuner/static/store/faceplate/builders/station-data.js, tests/js/store/faceplate-builders/station.test.js
- **Reads:** hqptuner/static/lib/api.js#api, hqptuner/static/store/faceplate/stations.js#stationTree, hqptuner/static/store/resolve.js#activePreset, hqptuner/static/model/builders/builder.js#NEW, hqptuner/static/model/builders/builder.js#removedFrom, hqptuner/static/store/faceplate/builders/shell.js#confirm, hqptuner/static/store/faceplate/builders/profile-data.js#PROFILE_COPY, tests/js/store/faceplate-builders/profile.test.js, docs/spec/testing.md
- **Decisions:** D-06, D-10, D-17, D-19
- **Action:** Tests first, run red. Behavior: the Station builder's store opens on the loaded station; its picker lists every saved station in the config reading's `profiles` order, then New station; picking one loads that station's saved settings (`api.preset(name)`, `GET /api/preset/{name}`) into the builder's own copy, and New station loads the running config (`api.preset("")`), never staging anything in the shared pending buffer (D-06); Delete is offered only for a saved station that is not the loaded one (D-10); a confirmed Delete calls the route Task 5 serves, re-reads the station list, and lands on the loaded station; a failed delete leaves the station picked and says why on the builder's failure line. Add the client method to `api.js`. Create `station-data.js` as the builder's copy module, holding every string this plan's store and body show: utility strings (title "Station builder", noun "Station", "New station", "Overview", button text) in plain wording, and the delete question as agent copy with a `// DRAFT` comment on its line (D-19: every agent line stays marked until the owner approves it). Reuse `builder.js` (`NEW`, `removedFrom`) and the shell's confirm line rather than re-deriving them.
- **Verify:** `scripts/gate.sh node --import ./tests/js/support/vendor-resolve.js --test tests/js/store/faceplate-builders/station.test.js` prints `exit=0`, and the file fails at the base commit (the store does not exist). Testing scope: opening on the loaded station, the picker's entries, switching filling the copy from the station's saved read and New from the running read, nothing staged on a switch, deletable false for the loaded station and true for another, delete calling the route and landing on the loaded station, a failed delete keeping the pick; stop there.

### Task 7: The header's Station builder shows its body with the Overview

- **Files:** hqptuner/static/components/faceplate/builders/StationBuilder.js, hqptuner/static/components/faceplate/builders/StationOverview.js, hqptuner/static/app.js, hqptuner/static/css/builder.css, tests/js/components/faceplate-builders/station.test.js
- **Reads:** hqptuner/static/app.js#shownBody, hqptuner/static/components/faceplate/builders/ProfileBuilder.js#ProfileBuilder, hqptuner/static/components/faceplate/builders/ProfileBuilder.js#ProfileRail, hqptuner/static/components/faceplate/builders/ProfileOverview.js#ProfileOverview, hqptuner/static/components/faceplate/builders/ProfileOverview.js#picker, hqptuner/static/components/faceplate/builders/ProfileOverview.js#askLine, hqptuner/static/components/faceplate/Header.js#Header, tests/js/components/faceplate-builders/profile.test.js, docs/spec/design-system.md, docs/spec/faceplate.md
- **Decisions:** D-10, D-17
- **Action:** Component tests first, run red. Behavior: with the body on `station` (the header's existing Station builder button), the plate shows the Station builder: a rail whose first entry is Overview reading the shown station's name (New station for New), and the Overview page with the title row and its close button, the Station picker, the Name window showing the shown station's name, the confirm line, and Delete only where Task 6 says it is deletable. Build it in the Profile builder's grammar and classes (`pbov`, `pbpick`, `bname`, `bask`, `pbfoot`), so `builder.css` needs a rule only where the Profile builder's do not already fit; read `docs/spec/design-system.md` before any CSS. In `app.js` `shownBody`, `station` returns the new body in place of the empty `data-body` div; that is the one caller-side change (one call site, `app.js`). Mark rail entries with `data-stage` the way `ProfileRail` does, since `tests/e2e/fit/test_views_fit_every_format.py` finds entries by it.
- **Verify:** `scripts/gate.sh node --import ./tests/js/support/vendor-resolve.js --test tests/js/components/faceplate-builders/station.test.js` prints `exit=0`, and the file fails at the base commit (the body is an empty div). `scripts/gate.sh .venv/bin/pytest -m e2e tests/e2e/fit/test_views_fit_every_format.py` prints `exit=0` (it already visits `station-builder`; it starts chromium and the app for about a minute). `scripts/gate.sh make check` prints `exit=0`. Testing scope: the body shown for `station`, the rail's Overview entry, the picker's options, Delete absent for the loaded station and present for another, the confirm line before the delete; store behavior is Task 6's; stop there.

### Task 8: The specs say what deleting a station does

- **Files:** docs/spec/state.md, docs/spec/api.md
- **Reads:** docs/spec/state.md, docs/spec/api.md
- **Decisions:** D-03, D-09, D-10
- **Action:** In `docs/spec/state.md` "Preset operations", rewrite the Delete bullet so it names everything that goes (the daemon mirror first and why, the store file, the snapshots, the listening mode, the auto-pilot record, the profile descriptions only that station's profiles carry, the profile membership inside its file), and that deleting the loaded station clears the active pointer and leaves the engine running unattributed. In "Live snapshots", keep "Deleting a config preset drops its station's snapshots" consistent with that. In `docs/spec/api.md`, add what `DELETE /api/preset/{name}` answers and its refusal codes, using the codes already in the Errors table. Soft-wrapped markdown (one paragraph per line), written with Edit, no em dashes.
- **Verify:** `scripts/gate.sh .venv/bin/python .claude/hooks/md-softwrap.py --check docs/spec/state.md docs/spec/api.md` prints `exit=0`; `grep -n "auto-pilot record" docs/spec/state.md` finds the Delete bullet, which it does not at the base commit; `scripts/gate.sh .venv/bin/python scripts/gates/check_docs.py .` prints `exit=0`. Testing scope: docs only, no tests.

## Notes

- The pin edit to `tests/api/errors/test_unserved_routes_gone.py` lands with the route (Task 5), not in a last pins plan: the route makes that case fail, and a commit may not carry a failing gate (`~/dev/CLAUDE.md` 11.4).
- "Its description" (D-03) is read as the descriptions of matrix profiles that only the deleted station holds, because `DescriptionStore` keys by profile name and no store keys a description by station. The owner should confirm this reading.
