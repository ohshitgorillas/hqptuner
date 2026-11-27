---
phase: 12
plan: 3
depends_on: [1, 2]
requirements:
  - STAT-01
files:
  - hqptuner/core/stationsave.py
  - tests/core/test_station_save.py
  - hqptuner/core/stationhardware.py
  - tests/core/test_station_hardware.py
  - hqptuner/api/models.py
  - hqptuner/api/routes/stations.py
  - tests/api/errors/test_station_routes.py
  - docs/spec/openapi.json
  - hqptuner/static/lib/api.js
  - hqptuner/static/store/faceplate/builders/station.js
  - hqptuner/static/store/faceplate/builders/station-data.js
  - tests/js/store/faceplate-builders/station.test.js
  - hqptuner/static/components/faceplate/builders/StationOverview.js
  - hqptuner/static/css/builder.css
  - tests/js/components/faceplate-builders/station.test.js
  - docs/spec/state.md
  - docs/spec/api.md
---

# Phase 12: Station builder - Plan 3: Save a station

## Goal

A user can build a station from scratch in the Station builder, change one, and delete one, as `docs/spec/faceplate.md` "Station builder" describes it. This plan makes Save real end to end: a New station, a station that is not loaded and the loaded station each save at the cost D-07 names, a changed Name renames (Plan 2), and Hardware answers land in every station.

## Must be true when done

- A New station named in the builder and saved appears in the station picker; every setting it holds equals the config that was running at the save, apart from the answers the builder wrote over it.
- Saving a station that is not loaded sends the daemon no restore and no restart; the station's saved file changes only where the builder's answers differ.
- Saving the loaded station shows, before the tap, that saving restarts the engine, and then restarts it running the saved station.
- Saving changed Hardware answers writes them into every stored station and restarts the engine once, never twice.
- Changing a saved station's Name and saving leaves it, and everything under its name, under the new name only.
- The Overview shows a state line, Discard and Save, and asks before a save overwrites another station of that name.

## Context

- Locked: D-05 (New = running config with the answers written over it), D-06 (the builder's own copy, never the pending buffer), D-07 (what a save costs), D-08 (Hardware in every station), D-04 (rename via Plan 2), D-19 (agent copy marked DRAFT).
- Planner's choice where D-07 is silent: the loaded station saves as its saved file with the answers written in, then loads it (`presetlane.load`, restore plus restart), the same base rule as a station that is not loaded; the builder shows the saved file's answers for every saved station, so what Save writes is what the builder showed.
- Layering: the save orchestration lives in `core` (it drives `presets.presetlane`, `presets.stationops` and `core.applyops`); `api` stays a thin adapter.
- Existing patterns: `hqptuner/presets/presetlane.py` `save` (realized running config through `engineconf.base_config_xml`, `presetconf.apply_edits`, `realized_config`) and `load`; `hqptuner/core/applyops.py` `ApplyOps.apply_engine`; `hqptuner/conf/engineconf.py` `set_engine_attrs`.
- Out of scope: the steps that produce the answers (Plans 5 and 6), the checks (Plan 4); any `CHANGELOG.md` entry; any idle gate.
- Every gate goes through `scripts/gate.sh`; `make check` pins most of the 18 cores for a few minutes.

## Tasks

### Task 1: A save that is not of the loaded station writes the store only

- **Files:** hqptuner/core/stationsave.py, tests/core/test_station_save.py
- **Reads:** hqptuner/presets/presetlane.py#save, hqptuner/presets/presetlane.py#NoRunningConfigToSaveError, hqptuner/presets/realized.py#realized_config, hqptuner/conf/engineconf.py#base_config_xml, hqptuner/conf/presetconf.py#apply_edits, hqptuner/presets/stationops.py, hqptuner/presets/store/presets.py#PresetStore, tests/support/fake_http.py, docs/spec/testing.md
- **Decisions:** D-05, D-07, D-04
- **Action:** Tests first, against `tests/support/fake_http.py`, run red. Plan the split first (`docs/spec/testing.md` rule 17): one pure decision returns, as a typed value, what a save costs given whether the target is the loaded station and whether Hardware answers changed (store only; store then load; store then a hardware restart), and the orchestrator executes it. This task executes the store-only case: a New station is the realized running config (as `presetlane.save` builds it, `NoRunningConfigToSaveError` when there is none) with the answers written over it through `presetconf.apply_edits`; a saved station that is not loaded is its saved file with the answers written over it; either is written to the store under the typed name and nothing is sent to the daemon beyond the read a New station's base needs, and the active pointer is not moved. When the save came from a saved station whose name differs from the typed one, Plan 2's rename runs first, then the write lands under the new name. An answer that is not a config field raises the conf layer's `GroundingError` subclass unchanged, for the route to refuse.
- **Verify:** `scripts/gate.sh .venv/bin/pytest -m "not live" -q tests/core/test_station_save.py` prints `exit=0`, and the file fails at the base (no module). Testing scope: the cost decision for its four input combinations, a New station's stored bytes reading the running config's values for unasked fields and the answers for asked ones, a not-loaded station's stored file changing only where answered, no restore or restart reaching the fake for either, the pointer unmoved, a rename-then-save leaving nothing under the old name, an unknown field refused; stop there.

### Task 2: Saving the loaded station restarts the engine on it

- **Files:** hqptuner/core/stationsave.py, tests/core/test_station_save.py
- **Reads:** hqptuner/presets/presetlane.py#load, hqptuner/lanes/settle.py, tests/presets/test_preset_lifecycle.py
- **Decisions:** D-07
- **Action:** Tests first, run red. Behavior: when the target is the loaded station, the save writes its saved file with the answers in (Task 1's base rule, see Context), then loads it through `presetlane.load`, so the daemon restarts once and runs the saved station, readback-confirmed the way `load` already confirms. A rename of the loaded station runs first (Plan 2, no restart of its own), and the load uses the new name. A daemon failure during the load raises for the route; the store write already landed and stays.
- **Verify:** `scripts/gate.sh .venv/bin/pytest -m "not live" -q tests/core/test_station_save.py` prints `exit=0`, and the new tests fail against Task 1's tree. Testing scope: exactly one restore reaches the fake, the fake's running config afterwards reads the answers, the loaded name renamed and still active; stop there.

### Task 3: Hardware answers land in every stored station

- **Files:** hqptuner/core/stationhardware.py, tests/core/test_station_hardware.py, hqptuner/core/stationsave.py, tests/core/test_station_save.py
- **Reads:** hqptuner/core/applyops.py#ApplyOps, hqptuner/conf/engineconf.py#set_engine_attrs, hqptuner/conf/engineconf.py#validate_overrides, hqptuner/conf/engineconf.py#read_engine_attrs, hqptuner/fields/register.py, hqptuner/presets/store/presets.py#PresetStore, docs/spec/wizard/wizard.md
- **Decisions:** D-08, D-07
- **Action:** Tests first, run red. Behavior: Hardware answers arrive as `<engine>` attribute overrides (`cuda`, `multicore`, `ecores`, `cuda_dev`, `cuda_cdev`, validated by `engineconf.validate_overrides`); writing them sets those attributes in every station HQPTuner's store holds (`set_engine_attrs` on each file, saved with an audited trigger naming the hardware write), leaving every other byte of each file as it was; one station that cannot be written does not stop the rest, and the result names each station's outcome. In the save: when the target is the loaded station, its own file carries the overrides before Task 2's load, so that load is the one restart; otherwise, when the overrides differ from what the running config holds, the running daemon takes them through `ApplyOps.apply_engine`, the one restart. Never two restarts for one Save. One comparison decides the restart on a station that is not loaded, here and in Task 5's cost line: the overrides against the running config's `<engine>` attributes. Overrides equal to the running config restart nothing, and are still written into every stored station that holds something else; overrides equal to the running config and to every stored station write nothing.
- **Verify:** `scripts/gate.sh .venv/bin/pytest -m "not live" -q tests/core/test_station_hardware.py tests/core/test_station_save.py` prints `exit=0`, and the new tests fail against Task 2's tree. Testing scope: every stored station's `<engine>` reading the overrides afterwards with nothing else changed, one unwritable station not blocking the others, one restore reaching the fake for a loaded save with hardware and for a not-loaded save with hardware, none for hardware equal to the running config, with the stored stations that differed still written; `apply_engine` itself is covered by its own tests; stop there.

### Task 4: The served station save

- **Files:** hqptuner/api/models.py, hqptuner/api/routes/stations.py, tests/api/errors/test_station_routes.py, docs/spec/openapi.json
- **Reads:** hqptuner/api/routes/stations.py, hqptuner/api/models.py#EngineBody, hqptuner/api/deps.py#preset_refusals, hqptuner/api/deps.py#Reported, hqptuner/api/routes/apply.py#apply, scripts/gates/check_openapi.py, scripts/fuzz/fuzzgen.py#classify
- **Decisions:** D-07, D-08
- **Action:** Tests first, run red. Behavior: a `PUT` on `/api/preset/{name}`, in the router Plan 1 added, saves a station under `{name}` through Tasks 1-3, its body naming the station the builder started from (empty for New), the answers as config fields and the Hardware overrides (absent when the step was not answered). It answers the saved name and whether it restarted the engine; a name the store refuses answers `name_invalid`; an answer that is not a config field or an override outside its domain answers `invalid_input`; a daemon failure answers as `preset_refusals` maps it. No idle gate (`api/deps.py` docstring). Accept the OpenAPI snapshot with `--write`. `fuzzgen.classify` already treats this non-GET route as `never`.
- **Verify:** `scripts/gate.sh .venv/bin/pytest -m "not live" -q tests/api/errors/test_station_routes.py` prints `exit=0`, and the new tests fail against Task 3's tree (the method is not served); `scripts/gate.sh .venv/bin/python scripts/gates/check_openapi.py` prints `exit=0`. Testing scope: the answer's two facts and the three refusal codes at REST; what a save writes is Tasks 1-3's; stop there.

### Task 5: The builder's store saves, discards and says what Save costs

- **Files:** hqptuner/static/lib/api.js, hqptuner/static/store/faceplate/builders/station.js, hqptuner/static/store/faceplate/builders/station-data.js, tests/js/store/faceplate-builders/station.test.js
- **Reads:** hqptuner/static/store/faceplate/builders/station.js, hqptuner/static/model/builders/builder.js#stateOf, hqptuner/static/model/builders/builder.js#savePlan, hqptuner/static/model/builders/builder.js#shownName, hqptuner/static/store/faceplate/builders/profile-save.js, hqptuner/static/store/faceplate/builders/profile-data.js#PB_COPY
- **Decisions:** D-06, D-07, D-04, D-19
- **Action:** Tests first, run red. Behavior: the builder's copy holds the Name typed and the answers; it reads dirty when either differs from what the shown station was opened with; Discard puts the copy back to that; the state line and the Discard / Save switches come from `builder.js` `stateOf`, with `restarts` true when the shown station is the loaded one or the Hardware answers differ from the running config's hardware settings (the Hardware answers are the machine's, so the copy opens with the running config's, and this is the same comparison Task 3's save restarts on, so the cost line never names a restart that does not come and no restart comes unannounced), and `live` true for the loaded station; Save follows `savePlan` (refused with no name, asks before overwriting another saved station of that name, else writes) and calls Task 4's route with the station it started from, the answers and the Hardware overrides, then re-reads the station list and lands on the saved station with the copy clean; a failed save keeps the copy dirty and says why on the builder's failure line. The answers stay in the builder's copy only (D-06). Add the client method to `api.js`. In `station-data.js`, add the state lines (one of them naming what the restart costs), the overwrite question and the no-name refusal as agent copy, each with a `// DRAFT` comment (D-19).
- **Verify:** `scripts/gate.sh node --import ./tests/js/support/vendor-resolve.js --test tests/js/store/faceplate-builders/station.test.js` prints `exit=0`, and the new tests fail against Plan 1's store. Testing scope: dirty on a Name change and on an answer change, Discard clean again, `restarts` for the loaded station and for Hardware answers that differ from the running config's and not otherwise, the save body carrying the start station and the answers, landing on the saved name, a failed save staying dirty, nothing staged in the pending buffer; `stateOf` and `savePlan` are covered in `tests/js/model/builders/builder.test.js`; stop there.

### Task 6: The Overview's foot carries the state line, Discard and Save

- **Files:** hqptuner/static/components/faceplate/builders/StationOverview.js, hqptuner/static/css/builder.css, tests/js/components/faceplate-builders/station.test.js
- **Reads:** hqptuner/static/components/faceplate/builders/StationOverview.js, hqptuner/static/components/faceplate/builders/ProfileOverview.js#foot, hqptuner/static/components/faceplate/builders/ProfileOverview.js#nameWindow, hqptuner/static/components/faceplate/drawer/controls.js#restartMark, docs/spec/design-system.md
- **Decisions:** D-07, D-10
- **Action:** Component tests first, run red. Behavior: the Name window takes typing into the builder's copy; the foot shows the state line from Task 5, with the restart mark when Save restarts the engine; Discard and Save sit after Delete (still shown only per D-10), switched off as Task 5's state says; the confirm line asks before an overwrite and Confirm then saves; a no-name Save shows the refusal under the state line. Follow `ProfileOverview.js` `foot` and `nameWindow` and their classes; `builder.css` only where they do not fit.
- **Verify:** `scripts/gate.sh node --import ./tests/js/support/vendor-resolve.js --test tests/js/components/faceplate-builders/station.test.js` prints `exit=0`, and the new tests fail against Plan 1's Overview. `scripts/gate.sh .venv/bin/pytest -m e2e tests/e2e/fit/test_views_fit_every_format.py` prints `exit=0` (about a minute of chromium). `scripts/gate.sh make check` prints `exit=0`. Testing scope: typing reaching the copy, the restart mark present for the loaded station and absent for another, Discard and Save switched as the store says, the overwrite question then a save on Confirm; stop there.

### Task 7: The specs say what saving a station does

- **Files:** docs/spec/state.md, docs/spec/api.md
- **Reads:** docs/spec/state.md, docs/spec/api.md
- **Decisions:** D-05, D-07, D-08
- **Action:** In `docs/spec/state.md` "Preset operations", amend Save so it holds both paths: the apply's save snapshots the running config as today, and the Station builder's save writes a New station as the running config with the answers over it, a station that is not loaded as its saved file with the answers over it and never restores, and the loaded station the same way followed by a load; Hardware answers go into every stored station with one restart. This retires the flagged sentence "snapshot the running config into the store" as the only rule. In `docs/spec/api.md`, add the save's body, answer and refusal codes beside Plan 1's delete. Soft-wrapped, Edit only, no em dashes.
- **Verify:** `grep -n "Station builder" docs/spec/state.md` finds the amended Save bullet, absent at the base; `scripts/gate.sh .venv/bin/python .claude/hooks/md-softwrap.py --check docs/spec/state.md docs/spec/api.md` prints `exit=0`; `scripts/gate.sh .venv/bin/python scripts/gates/check_docs.py .` prints `exit=0`. Testing scope: docs only.

## Notes

- Settings' Hardware acceleration "Apply to all stations" (`POST /api/engine` with `all_presets`) edits the daemon archive's `data/cfgs` mirrors, not HQPTuner's store; D-08 binds only the builder's Hardware answers, so this plan leaves Settings as it is. The owner may want Settings to follow the same rule.
