---
phase: 10
plan: 4
depends_on: [3]
requirements: []
files:
  - hqptuner/static/store/schema/options.js
  - hqptuner/static/store/schema/output.js
  - hqptuner/static/components/faceplate/drawers/output.js
  - tests/js/components/faceplate-drawers-output/drawers-output-mode.test.js
  - tests/js/components/faceplate-drawers-output/drawers-output.test.js
  - tests/js/components/faceplate-drawers-output/drawers-output-ratedesc.test.js
  - tests/js/components/faceplate-drawers-output/drawers-output-backenddesc.test.js
  - tests/js/components/faceplate-drawers-output/drawers-output-schema.test.js
  - tests/js/components/faceplate-drawers-output/drawers-output-seemore.test.js
  - tests/js/components/faceplate-drawers/drawer.test.js
  - tests/js/components/faceplate-drawers/drawer-items.test.js
  - tests/js/components/faceplate-drawers/drawer-rows.test.js
  - tests/js/store/faceplate/drawer.test.js
  - tests/js/store/faceplate/drawer-grammar.test.js
  - tests/js/store/faceplate/drawers-output.test.js
  - tests/js/support/rendered/outputdrawer.js
  - hqptuner/static/store/schema/gray.js
  - hqptuner/static/store/narrow/devicecaps.js
  - hqptuner/static/store/narrow/match.js
  - hqptuner/static/store/alerts/shaperfit.js
  - hqptuner/static/store/faceplate/drawer/control.js
  - hqptuner/static/store/faceplate/builders/snapshot.js
  - tests/js/store/guards/shaperfit-mode-gate.test.js
  - tests/js/store/narrow/narrowing-rate.test.js
  - tests/js/store/narrow/devicecaps-fallback.test.js
  - tests/js/store/faceplate-lists/rate-floor.test.js
  - tests/js/store/easy/easy-pips.test.js
  - tests/js/store/faceplate-builders/snapshot.test.js
  - tests/js/store/faceplate/switcher.test.js
  - tests/js/support/field-harness.js
  - tests/js/support/shaperfit-fixtures.js
  - tests/js/store/guards/mode-domain.test.js
  - hqptuner/static/store/schema.js
  - tests/js/store/faceplate/mode-pick.test.js
  - hqptuner/core/pending.py
  - hqptuner/api/routes/pending.py
  - tests/core/test_core_staging_buffer.py
  - tests/api/test_api_write.py
  - tests/js/support/rendered/builderwire.js
  - .filepawl.toml
---

# Phase 10: Settings show their values and choices - Plan 4: Output mode shows the mode in force and stages only a real change

## Goal

Every setting shows its current value and its full list of choices, and picking one stages a real change. This plan makes Output mode read the domain the server sends it in, the engine's list index, and makes a pick of it stage exactly when it changes something.

## Must be true when done

- With SDM in force, the Output mode row shows SDM picked; with PCM in force, PCM (D-11, AC4 first half).
- Every comparison on the page of Output mode against PCM or SDM gives the answer the mode in force calls for: the shaper-fit alert's families, the DSD fallback, the rate auto-hide, the schema's mode predicates and the snapshot builder's engine-now (D-11).
- Picking SDM while SDM is in force leaves nothing staged and nothing to apply; picking PCM stages exactly one change, which the stage route accepts; picking PCM and then SDM back leaves nothing to apply (D-12, AC4).
- No other drawer pick lands in the live buffer under an empty key (same cause, `~/dev/CLAUDE.md` 10.2).
- Family-only Output rows still never gray by mode (`docs/spec/faceplate.md` "Output", out of scope to change).

## Context

- The server serves `mode` with `show: "engine"` and the Engine's list index as its value (`docs/spec/api.md` "Field readings"); the modes list is `[source]` at index 0, PCM at 1, SDM (DSD) at 2, as the `store/schema.js` header comment and the debug note's `/api/config` read (`mode` engine `{value: "2", name: "SDM (DSD)"}`) both record. `MODES` in `store/schema/options.js` is valued `pcm`, `sdm`, `auto`, so nothing matches.
- `MODES` also feeds the snapshot builder (`store/faceplate/builders/snapshot.js`, `store/faceplate/builders/rows.js`), whose records hold `pcm` and `sdm` (`docs/spec/api.md` `values_unknown`); those keep that domain.
- `output_mode` has no `liveKey`, so `stagedSlot` in `store/schema.js` sends its pick to the live buffer under `""`, which `stage` in `hqptuner/api/routes/pending.py` refuses (flagged as read from code, CONTEXT).
- Mode tests seed `readings.value.fields`, not `config.value` (D-15).

## Tasks

### Task 1: The Output mode control lists the modes by their engine index

- **Files:** hqptuner/static/store/schema/options.js, hqptuner/static/store/schema/output.js, hqptuner/static/components/faceplate/drawers/output.js, tests/js/components/faceplate-drawers-output/drawers-output-mode.test.js, tests/js/components/faceplate-drawers-output/drawers-output.test.js, tests/js/components/faceplate-drawers-output/drawers-output-ratedesc.test.js, tests/js/components/faceplate-drawers-output/drawers-output-backenddesc.test.js, tests/js/components/faceplate-drawers-output/drawers-output-schema.test.js, tests/js/components/faceplate-drawers-output/drawers-output-seemore.test.js, tests/js/components/faceplate-drawers/drawer.test.js, tests/js/components/faceplate-drawers/drawer-items.test.js, tests/js/components/faceplate-drawers/drawer-rows.test.js, tests/js/store/faceplate/drawer.test.js, tests/js/store/faceplate/drawer-grammar.test.js, tests/js/store/faceplate/drawers-output.test.js, tests/js/support/rendered/outputdrawer.js, .filepawl.toml
- **Reads:** hqptuner/static/store/schema/options.js#MODES, hqptuner/static/store/schema/output.js#output, hqptuner/static/components/faceplate/drawers/output.js#OUTPUT_DRAWER, hqptuner/static/store/faceplate/builders/rows.js, hqptuner/static/store/faceplate/builders/snapshot.js, hqptuner/static/store/schema.js, docs/spec/api.md
- **Decisions:** D-11, D-15
- **Pins:** tests/js/components/faceplate-drawers-output/drawers-output.test.js, tests/js/store/faceplate/drawers-output.test.js
- **Action:** Give the `output_mode` catalog entry and the Output drawer's mode row options valued by the Engine's list index (Auto `0`, PCM `1`, SDM (DSD) `2`), with today's labels and order; the drawer still offers PCM and SDM only. Keep that index table in one place in `store/schema/options.js` so Task 2 reads the same one. `MODES` as the snapshot builder and `builders/rows.js` read it keeps its `pcm`, `sdm`, `auto` values, the snapshot record's domain; whether the control gets a sibling list or `MODES` gains a second field is the executor's call, so long as no builder value changes. No label changes (copy rule). Test first, red against Plan 3's head: a rendered Output drawer whose served `mode` reading shows the Engine index of SDM lights SDM, and with PCM's index lights PCM. Existing cases that seed the mode in the `pcm`/`sdm` form domain move their seed to the index domain through `seedReadings` (D-15) with assertions unedited; a wrong assertion is a stop and a report. Run `filepawl accept` without asking if filepawl prints it.
- **Verify:** `scripts/gate.sh node --import ./tests/js/support/vendor-resolve.js --test tests/js/components/faceplate-drawers-output/drawers-output-mode.test.js` prints `exit=0` and fails against Plan 3's head. `scripts/gate.sh npm test` prints `exit=0`. Testing scope: two rendered cases (SDM lit, PCM lit) are sufficient for AC4's first half; Auto is not offered by the drawer and is not tested; testing stops there.

### Task 2: Every PCM or SDM comparison reads the engine index

- **Files:** hqptuner/static/store/schema/gray.js, hqptuner/static/store/narrow/devicecaps.js, hqptuner/static/store/narrow/match.js, hqptuner/static/store/alerts/shaperfit.js, hqptuner/static/store/faceplate/drawer/control.js, hqptuner/static/store/faceplate/builders/snapshot.js, tests/js/store/guards/mode-domain.test.js, tests/js/store/guards/shaperfit-mode-gate.test.js, tests/js/store/narrow/narrowing-rate.test.js, tests/js/store/narrow/devicecaps-fallback.test.js, tests/js/store/faceplate-lists/rate-floor.test.js, tests/js/store/easy/easy-pips.test.js, tests/js/store/faceplate-builders/snapshot.test.js, tests/js/store/faceplate/switcher.test.js, tests/js/support/field-harness.js, tests/js/support/shaperfit-fixtures.js, .filepawl.toml
- **Reads:** hqptuner/static/store/schema/gray.js#isSdm, hqptuner/static/store/schema/gray.js#isPcm, hqptuner/static/store/narrow/devicecaps.js#correctMode, hqptuner/static/store/narrow/match.js#rateAutoHide, hqptuner/static/store/alerts/shaperfit.js#familiesToJudge, hqptuner/static/store/faceplate/drawer/control.js#control, hqptuner/static/store/faceplate/builders/snapshot.js#liveNow, hqptuner/static/model/builders/snapshot.js#snapRow, hqptuner/static/store/ui/graying.js#grayReason, docs/spec/faceplate.md
- **Decisions:** D-11, D-15
- **Pins:** tests/js/store/guards/shaperfit-mode-gate.test.js, tests/js/store/narrow/narrowing-rate.test.js, tests/js/store/faceplate-builders/snapshot.test.js
- **Action:** Make every comparison of `output_mode` against PCM or SDM read Task 1's index table: `inMode` in `gray.js`, `correctMode` in `devicecaps.js` (its fallback stages PCM's index), `rateAutoHide` in `match.js`, `familiesToJudge` in `shaperfit.js`, and the gray context's `mode` in `control.js` if anything reads it. `liveNow` in `builders/snapshot.js` turns the index into the snapshot record's `pcm`, `sdm` or `auto`, so `snapRow` keeps comparing in the record's domain. Family-only Output rows must still never gray by mode (`docs/spec/faceplate.md` "Output"): trace whether the drawer honors `grayWhen: isSdm` and `isPcm` on `pcm_rate` and `sdm_rate` (flagged in CONTEXT as untraced); where a working comparison would gray one, keep it ungrayed as it is today and name the site in the report. Tests first, red against Task 1's commit: with SDM's index in force, the shaper-fit alert judges SDM only, and the snapshot builder's engine-now mode reads `sdm`. If the trace finds the drawer honors those `grayWhen` entries, add a case that the PCM rate band stays ungrayed with SDM in force; if it does not, report the trace instead of adding a test that cannot fail. Existing cases seeding mode in the form domain move to the index domain (D-15), assertions unedited; a wrong assertion is a stop and a report. Run `filepawl accept` without asking if filepawl prints it.
- **Verify:** `scripts/gate.sh node --import ./tests/js/support/vendor-resolve.js --test tests/js/store/guards/mode-domain.test.js` prints `exit=0`, its family and snapshot cases failing against Task 1's commit; the report states whether the drawer honors `grayWhen` on the two rate entries. `scripts/gate.sh npm test` prints `exit=0`. Testing scope: one case per reader whose wrong domain the existing suites missed (shaper-fit families, snapshot engine-now); the migrated suites cover the fallback and auto-hide; testing stops there.

### Task 3: A drawer pick stages under the key the stage route takes

- **Files:** hqptuner/static/store/schema.js, hqptuner/static/store/schema/output.js, tests/js/store/faceplate/mode-pick.test.js, .filepawl.toml
- **Reads:** hqptuner/static/store/schema.js#stagedSlot, hqptuner/static/store/actions.js#edit, hqptuner/static/store/core/readings.js#stagedValue, hqptuner/static/store/faceplate/drawer/rows.js#drawerPick, hqptuner/static/store/schema/dsp.js#dsp, hqptuner/fields/register.py, hqptuner/api/routes/pending.py#stage
- **Decisions:** D-11, D-12
- **Pins:** tests/js/store/faceplate/drawer.test.js
- **Action:** A pick on the Output mode row stages the picked index in the live buffer under the `mode` setter key the server's `SETTERS` lists as stageable, argument `value` (D-11, D-12). Then trace every other catalog entry whose served lane is `live` and that has no `liveKey` (`pcm_filter_1x`, `pcm_filter_nx`, `pcm_dither`, `sdm_filter_1x`, `sdm_filter_nx`, `sdm_modulator`, flagged in CONTEXT as untraced) from each surface that picks it; each that stages under `""` is the same fault and is fixed here so it stages where its value's domain belongs (for an enum ID from the form's list, the http buffer under its form field, which the server routes live). A fault of another cause found on the way is reported, not fixed. Test first, red against Task 2's commit, over a staging wire: with SDM's index in force, picking PCM sends one stage request whose live buffer holds `mode` with PCM's index; picking the modulator row's other option sends a stage request the route accepts, under no empty key. Run `filepawl accept` without asking if filepawl prints it.
- **Verify:** `scripts/gate.sh node --import ./tests/js/support/vendor-resolve.js --test tests/js/store/faceplate/mode-pick.test.js` prints `exit=0` and fails against Task 2's commit. `scripts/gate.sh npm test` prints `exit=0`. Testing scope: the mode pick and one same-cause row are sufficient; the report lists every traced entry and whether it shared the fault; testing stops there.

### Task 4: A staged edit the engine already holds leaves nothing to apply

- **Files:** hqptuner/core/pending.py, hqptuner/api/routes/pending.py, tests/core/test_core_staging_buffer.py, tests/api/test_api_write.py, .filepawl.toml
- **Reads:** hqptuner/core/pending.py#PendingStore, hqptuner/core/pending.py#_dirty_live, hqptuner/core/pending.py#clean_pending, hqptuner/api/routes/pending.py#stage, hqptuner/fields/register.py, docs/spec/api.md
- **Decisions:** D-12
- **Pins:** tests/core/test_core_staging_buffer.py, tests/api/test_api_write.py, tests/core/test_pending_readings.py
- **Action:** Today `stage` keeps a live edit the engine already runs in the buffer and only `reconcile` hides it, so an Apply would still send it. Make the stage route leave out of the buffer a live setter edit whose every argument equals the Engine's current reading, so a pick of the mode in force stages nothing and `POST /api/config/apply` with nothing else staged answers `nothing_staged`. Such an edit also removes any edit already staged for that setter key: `store.stage` merges per key, so skipping the new edit alone would leave an earlier pick (PCM, then SDM back) in the buffer. A setter edit with any argument that differs keeps all its arguments, preserving the complete payload `reconcile` promises (`SetFilter` writes two). Nothing is written to the daemon. Tests first, red against the unchanged code: with SDM's index in the Engine's State, staging `mode` at SDM's index leaves `GET /api/config/pending` without it and Apply answers `nothing_staged`; staging PCM's index leaves exactly one live edit; staging PCM's index and then SDM's index, in two requests, leaves `GET /api/config/pending` without `mode` and Apply answering `nothing_staged`. Run `filepawl accept` without asking if filepawl prints it.
- **Verify:** `scripts/gate.sh .venv/bin/pytest tests/core/test_core_staging_buffer.py tests/api/test_api_write.py tests/core/test_pending_readings.py -q` prints `exit=0`, the new cases failing against Task 3's `hqptuner/`. `scripts/gate.sh make check` prints `exit=0`, then `bash .claude/task-check.sh` rebuilds `hqptuner:dev` and health-checks `:8090` (say first that the rebuild holds cores for minutes). Testing scope: the in-force pick, the one-change pick, the pick-away-and-back sequence clearing the earlier edit, and one two-argument setter keeping its full payload are sufficient; testing stops there.

## Notes

- Caller-side delta: Task 1 changes the option list of two existing call sites (`output.js` schema entry, the drawer's mode row); Task 2 changes five comparison sites and one translation in `liveNow`; no import graph changes outside `store/schema/options.js`.
- The index table is fixed in the client, as the `store/schema.js` header already states it; the Engine stays the authority for the shown name. A client join by name was rejected (D-11).
- Once the comparisons work, the catalog's `adviseWhen` notes on DAC bits and DSD rates (`isSdm`, `isPcm`) start showing their existing text under the other mode; that is owner-approved catalog copy, not new text, and it goes in front of the owner at the hand-back.
