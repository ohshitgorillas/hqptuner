---
phase: 10
plan: 3
depends_on: [2]
requirements: []
files:
  - hqptuner/static/store/resolve.js
  - hqptuner/static/store/ui/options.js
  - hqptuner/static/model/store/reading.js
  - tests/js/support/readings.js
  - tests/js/store/faceplate-lists/served-choices.test.js
  - tests/js/components/faceplate-builders/rows.test.js
  - tests/js/components/faceplate-drawers/drawer-rows.test.js
  - tests/js/components/faceplate-drawers/drawers-fft-catalog.test.js
  - tests/js/components/faceplate-drawers/drawers-modes-schema.test.js
  - tests/js/components/faceplate-drawers/drawers-resampling-two-stage.test.js
  - tests/js/components/faceplate-drawers/drawer.test.js
  - tests/js/components/faceplate-drawers-output/drawers-output-backenddesc.test.js
  - tests/js/components/faceplate-drawers-output/drawers-output.test.js
  - tests/js/components/faceplate-lists/default-mark.test.js
  - tests/js/components/faceplate-lists/option-list.test.js
  - tests/js/components/faceplate-settings/engine-rows.test.js
  - tests/js/store/faceplate/drawer-grammar.test.js
  - tests/js/store/faceplate/drawer-plate.test.js
  - tests/js/store/faceplate/drawers-output.test.js
  - tests/js/store/faceplate-lists/dsd-kind.test.js
  - tests/js/store/faceplate-lists/facets.test.js
  - tests/js/store/faceplate-lists/options.test.js
  - tests/js/store/faceplate-lists/rate-cap.test.js
  - tests/js/store/faceplate-lists/rate-floor.test.js
  - tests/js/store/faceplate/rail-now.test.js
  - tests/js/store/guards/sdm-hide-superseded.test.js
  - tests/js/store/guards/shaperfit-alerts.test.js
  - tests/js/store/guards/shaperfit-graying.test.js
  - tests/js/store/guards/shaperfit-mode-gate.test.js
  - tests/js/support/rendered/builderwire.js
  - tests/js/support/rendered/filter-fields.js
  - tests/js/support/rendered/outputdrawer.js
  - tests/js/support/listsfixture.js
  - tests/js/support/shaperfit-fixtures.js
  - hqptuner/static/store/faceplate/drawer/grammar.js
  - hqptuner/static/components/faceplate/drawers/output.js
  - tests/js/components/faceplate-drawers-output/drawers-output-schema.test.js
  - tests/js/components/faceplate-drawers/drawer-items.test.js
  - hqptuner/static/components/faceplate/drawer/controls.js
  - hqptuner/static/store/faceplate/drawer/control.js
  - hqptuner/static/model/store/bounds.js
  - tests/js/components/faceplate-drawers/number-bounds.test.js
  - tests/js/model/store/reading.test.js
  - tests/js/store/core/readings.test.js
  - tests/core/test_field_bounds.py
  - tests/core/test_field_choices.py
  - tests/core/test_field_unread.py
  - tests/core/test_field_readings.py
  - tests/api/test_config_reading.py
  - tests/support/realforms.py
  - .filepawl.toml
---

# Phase 10: Settings show their values and choices - Plan 3: The page lists the served choices and keeps numbers in their limits

## Goal

Every setting shows its current value and its full list of choices, and picking one stages a real change. This plan makes every list on the page read the choices Plan 2 serves, shows a backend's rows only where the daemon has that backend, and has every number box take and keep the served limits.

## Must be true when done

- Rate conversion, Remodulator structure, PCM rate conversion, Backend, the device pickers, idle time, short buffer, FFT size, pipelines, noise filter, the dormant chain's menus, the faceplate's conversion labels and the shaper-fit alert all read the choices on the served reading; nothing on the page reads the `config` signal (D-10).
- Each of those lists shows exactly the served choices in their order, the current one picked (AC1, store half).
- With a daemon whose form has no ALSA backend, no ALSA row or device picker shows, Combo included (D-06, AC5 page half).
- A drawer number box's min, max and step are the served reading's limits (D-04); a typed number outside them commits as the nearest bound and stages exactly one change of that bound (AC3).

## Context

- Every list reads through `optionsFor` in `hqptuner/static/store/ui/options.js`, which reads `configByName` in `hqptuner/static/store/resolve.js`, a map over the `config` signal no production code fills. `rowOptions` (drawer rows, `deviceView`), `configLabel` in `store/faceplate/chain.js`, `chainControls` in `store/live/chains.js` and `shaperName` in `store/alerts/shaperfit.js` all go through it, so the fix is at that one source.
- `matrixByName` and `matrixConfig` stay as they are: `/api/matrix` fills them (out of scope).
- JS tests for lists seed `readings.value.fields` through `seedReadings` and `fieldReading` in `tests/js/support/readings.js`, not `config.value` (D-15). A `config.value` seed carrying options or a backend list is the retired shape (recalled D-01, v2.0.0/phases/3/CONTEXT.md).
- AC3, as amended by the owner's decision of 2026-11-25: a typed 64 in DAC bits commits as the nearest bound and stages exactly one change of 32, never 64. `docs/spec/faceplate.md` "Number box" ("A number outside the bounds commits as the nearest bound") holds and is not changed.

## Tasks

### Task 1: Every list reads the choices on the served reading

- **Files:** hqptuner/static/store/resolve.js, hqptuner/static/store/ui/options.js, hqptuner/static/model/store/reading.js, tests/js/support/readings.js, tests/js/store/faceplate-lists/served-choices.test.js, tests/js/components/faceplate-builders/rows.test.js, tests/js/components/faceplate-drawers/drawer-rows.test.js, tests/js/components/faceplate-drawers/drawers-fft-catalog.test.js, tests/js/components/faceplate-drawers/drawers-modes-schema.test.js, tests/js/components/faceplate-drawers/drawers-resampling-two-stage.test.js, tests/js/components/faceplate-drawers/drawer.test.js, tests/js/components/faceplate-drawers-output/drawers-output-backenddesc.test.js, tests/js/components/faceplate-drawers-output/drawers-output.test.js, tests/js/components/faceplate-lists/default-mark.test.js, tests/js/components/faceplate-lists/option-list.test.js, tests/js/components/faceplate-settings/engine-rows.test.js, tests/js/store/faceplate/drawer-grammar.test.js, tests/js/store/faceplate/drawer-plate.test.js, tests/js/store/faceplate/drawers-output.test.js, tests/js/store/faceplate-lists/dsd-kind.test.js, tests/js/store/faceplate-lists/facets.test.js, tests/js/store/faceplate-lists/options.test.js, tests/js/store/faceplate-lists/rate-cap.test.js, tests/js/store/faceplate-lists/rate-floor.test.js, tests/js/store/faceplate/rail-now.test.js, tests/js/store/guards/sdm-hide-superseded.test.js, tests/js/store/guards/shaperfit-alerts.test.js, tests/js/store/guards/shaperfit-graying.test.js, tests/js/store/guards/shaperfit-mode-gate.test.js, tests/js/support/rendered/builderwire.js, tests/js/support/rendered/filter-fields.js, tests/js/support/rendered/outputdrawer.js, tests/js/support/listsfixture.js, tests/js/support/shaperfit-fixtures.js, .filepawl.toml
- **Reads:** hqptuner/static/store/resolve.js#configByName, hqptuner/static/store/resolve.js#httpFieldMap, hqptuner/static/store/ui/options.js#optionsFor, hqptuner/static/store/faceplate/drawer/rows.js#rowOptions, hqptuner/static/store/faceplate/chain.js#configLabel, hqptuner/static/store/live/chains.js#chainControls, hqptuner/static/store/alerts/shaperfit.js#shaperName, hqptuner/static/store/faceplate/drawers/output.js#deviceView, hqptuner/static/store/faceplate/drawers/loudness.js#formBounds, tests/js/support/readings.js#fieldReading, tests/js/support/readings.js#seedReadings, docs/spec/testing.md
- **Decisions:** D-09, D-10, D-15
- **Pins:** tests/js/store/guards/sdm-hide-superseded.test.js, tests/js/components/faceplate-drawers/drawer-rows.test.js, tests/js/support/listsfixture.js
- **Action:** Add Plan 2 Task 1's choices member to the `FieldReading` typedef in `hqptuner/static/model/store/reading.js`, and to `fieldReading`'s defaults in `tests/js/support/readings.js` so a seeded reading has the served shape. Make `optionsFor` for the `config` and `backends` kinds build its options from the served reading's choices of the named field (`readings` in `store/core/readings.js`), keeping its `dropSupersededTwoStage` prune for the SDM filter fields; `configByName` and the non-matrix branch of `httpFieldMap` stop reading `config.value` (remove what has no reader left; knip decides). Leave `matrixByName` and the `matrix` kind as they are. Write the new store test first, red against the unchanged code: seeding readings whose `sdm_conversion`, `integrator`, `pcm_conversion` and `backend` carry choices, the row options list exactly those values and labels in order and the current one is `cur` (AC1). Then migrate the suites that turn red once `configByName` stops reading `config.value`: the 24 test files in Files, which the JS suite turned red (68 failures) when `configByName` was emptied at f8f5c4d9, and the five helpers their failing seeds come through (`rendered/builderwire.js`, `rendered/filter-fields.js`, `rendered/outputdrawer.js`, `listsfixture.js`, `shaperfit-fixtures.js`). Move each such seed's options into the served readings through `seedReadings`/`fieldReading` and drop the dead `config.value` key, leaving every assertion unedited. A helper migrates in place and keeps its exported surface, so a declared test that failed only through it may need no edit, and its other consumers need none; a consumer outside Files that turns red is a stop and a report, never an undeclared edit. A test whose assertion is wrong once its input is the served shape is a found defect: stop and report it. Leave a `config.value` assignment that feeds no reader untouched unless the file is being migrated anyway. Run `filepawl accept` without asking if filepawl prints it.
- **Verify:** `scripts/gate.sh node --import ./tests/js/support/vendor-resolve.js --test tests/js/store/faceplate-lists/served-choices.test.js` prints `exit=0`, and the same file against the pre-change `hqptuner/static` fails on empty option lists. `grep -rn "config\.value\|configByName" hqptuner/static --include='*.js'` prints no production read of the `config` signal. `scripts/gate.sh npm test` prints `exit=0`. `scripts/gate.sh make check` prints `exit=0`. Testing scope: one source feeds every list, so one store-lane test of four lists through `rowOptions` is sufficient new evidence; the migrated suites are the regression coverage for the chain labels, the dormant chain, the device picker and the shaper-fit alert; testing stops there.

### Task 2: A backend's rows show only where the daemon has that backend

- **Files:** hqptuner/static/store/faceplate/drawer/grammar.js, hqptuner/static/components/faceplate/drawers/output.js, tests/js/store/faceplate/drawers-output.test.js, tests/js/components/faceplate-drawers-output/drawers-output.test.js, tests/js/components/faceplate-drawers-output/drawers-output-schema.test.js, tests/js/components/faceplate-drawers/drawer-items.test.js, tests/js/support/rendered/outputdrawer.js, tests/js/store/faceplate/drawer-grammar.test.js, .filepawl.toml
- **Reads:** hqptuner/static/store/faceplate/drawer/grammar.js#groupShown, hqptuner/static/store/faceplate/drawer/grammar.js#shownKeys, hqptuner/static/components/faceplate/drawers/output.js#OUTPUT_DRAWER, hqptuner/static/components/faceplate/drawers/output.js#DeviceRow, hqptuner/static/store/ui/backends.js, tests/js/support/rendered/outputdrawer.js, tests/js/components/faceplate-drawers/drawer-items.test.js#netHidden
- **Decisions:** D-06
- **Pins:** tests/js/store/faceplate/drawer-grammar.test.js, tests/js/store/faceplate/drawers-output.test.js, tests/js/components/faceplate-drawers-output/drawers-output-schema.test.js, tests/js/components/faceplate-drawers/drawer-items.test.js
- **Action:** A backend group (its rows, its stacks and its device picker) shows only while the served `backend` reading's choices list that backend, ALSA included, and the effective backend is that backend or `combo`; before the choices are served, no backend group shows (D-06). Keep the rule where `groupShown` decides it today, so `shownKeys` and the drawer's staged-key count follow it with no second rule. Test first, red against Task 1's commit: with `combo` in force and served backend choices of `network` and `combo` only, the Output drawer renders the Network rows and no ALSA row or ALSA device picker. The cases this rule turns red were found by running the JS suite at f8f5c4d9 with `groupShown` hiding every backend group (D-06 with no choices served, which hides at least as much as D-06 itself): nine tests, in `drawers-output-schema.test.js`, the component `drawers-output.test.js` and `drawer-items.test.js`, and no other file. Those cases gain the backend choices their scene assumes as input, with assertions unedited: the Output drawer scenes through `tests/js/support/rendered/outputdrawer.js`, which seeds the served readings for them, and the `netHidden` cases in `drawer-items.test.js` through `seedReadings`. The report lists each case that gained an input. An assertion contradicting D-06 is a stop and a report, never an edit; so is a red case in a file outside Files. Run `filepawl accept` without asking if filepawl prints it.
- **Verify:** `scripts/gate.sh node --import ./tests/js/support/vendor-resolve.js --test tests/js/components/faceplate-drawers-output/drawers-output.test.js tests/js/components/faceplate-drawers-output/drawers-output-schema.test.js tests/js/components/faceplate-drawers/drawer-items.test.js tests/js/store/faceplate/drawer-grammar.test.js` prints `exit=0`, the new case failing against Task 1's commit. `scripts/gate.sh npm test` prints `exit=0`. Testing scope: one rendered case without ALSA under Combo, plus the existing cases that keep Network and ALSA showing when the form lists both, is sufficient for AC5's page half; testing stops there.

### Task 3: A number box takes its limits from the served reading

- **Files:** hqptuner/static/components/faceplate/drawer/controls.js, tests/js/components/faceplate-drawers/number-bounds.test.js, .filepawl.toml
- **Reads:** hqptuner/static/components/faceplate/drawer/controls.js#number, hqptuner/static/store/faceplate/drawer/control.js#control, hqptuner/static/store/core/readings.js#field, docs/spec/faceplate.md
- **Decisions:** D-04
- **Pins:** tests/js/components/faceplate-drawers/drawer-rows.test.js
- **Action:** The drawer `number` control renders its `min`, `max` and `step` from the field's served `bounds` (`field(key).value.bounds`), never from the catalog entry (D-04); with no served bounds it renders none of the three. Test first, red against the unchanged code: a rendered DAC bits row whose served reading carries bounds 0, 32, 1 renders an input with those three attributes. Run `filepawl accept` without asking if filepawl prints it.
- **Verify:** `scripts/gate.sh node --import ./tests/js/support/vendor-resolve.js --test tests/js/components/faceplate-drawers/number-bounds.test.js` prints `exit=0` and fails against Task 2's commit. `scripts/gate.sh npm test` prints `exit=0`. Testing scope: one rendered row carrying three served limits is sufficient; the catalog-limit path is removed, not tested; testing stops there.

### Task 4: A typed number outside the served limits commits as the nearest bound

- **Files:** hqptuner/static/components/faceplate/drawer/controls.js, hqptuner/static/store/faceplate/drawer/control.js, hqptuner/static/model/store/bounds.js, tests/js/components/faceplate-drawers/number-bounds.test.js, .filepawl.toml
- **Reads:** hqptuner/static/components/faceplate/drawer/controls.js#number, hqptuner/static/store/actions.js#setControl, docs/spec/faceplate.md, docs/spec/testing.md
- **Pins:** tests/js/components/faceplate-drawers/number-bounds.test.js
- **Action:** Follow AC3 as the owner amended it and `docs/spec/faceplate.md` "Number box", which holds unchanged: a committed number outside the served bounds commits as the nearest bound, so a typed 64 in DAC bits bounded 0 to 32 stages exactly one change, of 32, and never 64; a typed 12 stages 12; a blank or non-numeric box still commits nothing. The decision is one pure function of the typed value and the bounds (`docs/spec/testing.md` rule 17); where it lives is the executor's call, and the new `hqptuner/static/model/store/bounds.js` is declared for it. A box with no served bounds commits what was typed. Tests first, red against Task 3's commit: the pure function's answers for inside, above and below, and one rendered commit of 64, from a DAC bits value other than 32, that sends exactly one stage request holding DAC bits at 32 over a staging wire. Run `filepawl accept` without asking if filepawl prints it.
- **Verify:** `scripts/gate.sh node --import ./tests/js/support/vendor-resolve.js --test tests/js/components/faceplate-drawers/number-bounds.test.js` prints `exit=0`, the new cases failing against Task 3's commit. `scripts/gate.sh make check` prints `exit=0`, then `bash .claude/task-check.sh` rebuilds `hqptuner:dev` and health-checks `:8090` (say first that the rebuild holds cores for minutes). Testing scope: three function answers and one rendered commit staging one change of 32 are sufficient; no sweep of every number row; testing stops there.

## Notes

- Caller-side delta: Task 1 changes one function body (`optionsFor`) and one computed (`configByName`); its callers in `rows.js`, `chain.js`, `live/chains.js`, `shaperfit.js` and `drawers/output.js` change by zero lines. The migration touches test seeds only.
- Lease derivation, Tasks 1 and 2: both lists come from running the JS suite (`node --test`, 348 files, concurrency 4) in a throwaway detached worktree at f8f5c4d9, removed afterwards. Baseline: `exit=0`. With `configByName` emptied: 68 failures in the 24 test files Task 1 declares, whose failing seeds sit in those files or in the five declared helpers. With `groupShown` hiding every backend group: 9 failures in the three test files Task 2 declares. `drawers-modes.test.js`, `drawers-output-ratehead.test.js`, `apply-summary.test.js`, `bufferwarn.test.js` and `xref.test.js` stayed green in that run and are not declared.
- AC3: the owner ruled on 2026-11-25 that a typed 64 commits as the nearest bound and stages one change of 32; the spec line is not changed.
- After Task 1 the `config` signal in `store/signals.js` has no production reader and about 80 test files still assign it; retiring it is not in this phase.
