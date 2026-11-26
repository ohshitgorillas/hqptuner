---
phase: 10
plan: 5
depends_on: [1, 2, 3, 4]
requirements: []
files:
  - tests/support/fake_http.py
  - tests/e2e/support/stack.py
  - tests/e2e/conftest.py
  - tests/e2e/test_settings_list_the_forms_choices.py
  - tests/e2e/test_channels_and_dac_bits_stage.py
  - tests/e2e/test_output_mode_in_force.py
  - hqptuner/core/fieldreadings.py
  - hqptuner/core/fieldvalues.py
  - hqptuner/static/model/store/reading.js
  - tests/core/test_field_readings.py
  - tests/api/test_config_reading.py
  - tests/js/model/store/reading.test.js
  - docs/spec/api.md
  - docs/spec/faceplate.md
  - docs/spec/openapi.json
  - .filepawl.toml
---

# Phase 10: Settings show their values and choices - Plan 5: The browser meets HQPlayer's real form

## Goal

Every setting shows its current value and its full list of choices, and picking one stages a real change. This plan proves it in a real browser against a daemon fake serving HQPlayer's own 6.2.1 form, then puts it in front of the owner against the live daemon.

## Must be true when done

- In the browser, with the fake serving HQPlayer's real 6.2.1 `/config` form, Backend, Rate conversion, Remodulator structure and PCM rate conversion each list exactly the form's choices in its order, the form's current one picked (AC1).
- Channels switches between Stereo, 5.1, 7.1 and Manual: a switch to Stereo, 5.1 or 7.1 stages one change; a switch to Manual puts the current number of channels in the box and stages nothing, and a change to that number stages one change (owner decision 2026-11-25); DAC bits shows its value, a typed value inside 0 to 32 stages one change and a typed 64 commits as the nearest bound, staging exactly one change of 32 and never 64 (AC3, as amended by the owner 2026-11-25).
- With SDM in force, Output mode shows SDM picked; picking SDM leaves nothing to apply; picking PCM stages one change (AC4).
- At the hand-back URL against the live daemon, the six controls from the debug note show the daemon's current values, seen by the owner (AC7).

## Context

- The e2e suite drives `python -m hqptuner` against `tests/support/fake_http.py` and `tests/support/fake_control.py` (`docs/spec/testing.md` "Markers"); `_http_render` builds a small hand-made form today, and other suites read it, so the real form is served on request and the default stays.
- `fake_control.py` already maps `pcm` and `sdm` to State indices `1` and `2`.
- E2E rules: bounded condition-polls only, one plain `assert` per test, controls found by wire identity (`data-k`, `data-v`), never by copy (`docs/spec/testing.md` rules 7, 9).

## Tasks

### Task 1: The HTTP fake can serve HQPlayer's real form

- **Files:** tests/support/fake_http.py, tests/e2e/support/stack.py, tests/e2e/conftest.py, .filepawl.toml
- **Reads:** tests/support/fake_http.py#_http_render, tests/support/fake_http.py#state, tests/support/fake_http.py#_http_get_response, tests/e2e/support/stack.py#stack, tests/e2e/conftest.py, tests/support/fixtures/config-form-6.2.1.html
- **Action:** Let the 8088 fake answer `GET /config` with the committed `tests/support/fixtures/config-form-6.2.1.html` when its state asks for it, with the backend and the values the e2e tests stage reflected the way the fake already reflects its own state, so a restore the app applies reads back. The default state keeps today's hand-made form, so no other suite changes. How a test asks for it (a state key, a stack option) is the executor's call; the fake answers from the fixture as a table, never by re-deriving HQPlayer's markup (`docs/spec/testing.md` rule 13). Run `filepawl accept` without asking if filepawl prints it.
- **Verify:** `scripts/gate.sh .venv/bin/pytest -m "not live" -q` prints `exit=0` (the default form is unchanged for every offline suite). A one-off `.venv/bin/python -c` that spawns the fake with the real form asked for and parses its `/config` answer with `parse_config_form` prints 8 options for `integrator`. Testing scope: support code, proven by the suites that use it in Tasks 2 to 4; no test of the fake itself.

### Task 2: In the browser, the lists show the form's choices

- **Files:** tests/e2e/test_settings_list_the_forms_choices.py
- **Reads:** tests/e2e/test_ordinary_apply.py, tests/e2e/conftest.py, hqptuner/static/components/faceplate/drawer/controls.js, hqptuner/static/components/faceplate/drawers/output.js#OUTPUT_DRAWER
- **Decisions:** D-09, D-10
- **Action:** Against the real 6.2.1 form, the Backend switch and the Rate conversion, Remodulator structure and PCM rate conversion lists in their drawers each offer exactly the values the form lists for `backend`, `sdm_conversion`, `integrator` and `pcm_conversion`, in the form's order, with the form's current one picked (AC1). Expected values are read from the fixture through `parse_config_form`, never typed into the test. Bite proof: run the file against the phase's base commit in a temporary `git worktree` (the test, Task 1's support and Plan 1 Task 1's `tests/support/fixtures/config-form-6.2.1.html` copied in, no bare `git stash`), then remove the worktree. The proof is read per test, not per file: each test must fail there on its own assertion, never on a missing file or an import, and a test that passes at the base commit is named in the report with the reason.
- **Verify:** `scripts/gate.sh .venv/bin/pytest -m e2e tests/e2e/test_settings_list_the_forms_choices.py -q` prints `exit=0`; the base-commit run shows every test failing on its own assertion. Say before each run that it starts chromium and the app for about a minute. Testing scope: four lists over one real form are AC1's evidence; the store-lane test of Plan 3 covers the rest of the lists; testing stops there.

### Task 3: In the browser, Channels and DAC bits stage real changes

- **Files:** tests/e2e/test_channels_and_dac_bits_stage.py
- **Reads:** tests/e2e/test_ordinary_apply.py, hqptuner/static/components/faceplate/drawers/output.js#ChannelsRow, hqptuner/static/store/faceplate/drawers/output.js#pickChannelLayout
- **Decisions:** D-01, D-04
- **Action:** Against the real 6.2.1 form, in the Output drawer: each of Stereo, 5.1 and 7.1 on the Channels layout switch, picked from a different layout, stages one change; Manual, picked from a layout, shows that layout's number of channels in the enabled number box and leaves `GET /api/config/pending` empty, and a different number then typed in the box stages one change (owner decision 2026-11-25; `pickChannelLayout` already holds Manual without staging, so no plan changes it); DAC bits shows the form's value; a typed value inside the form's 0 to 32 stages one change; a typed 64, typed while DAC bits is not 32, leaves exactly one staged change, DAC bits at 32, and no 64 anywhere in the buffer (AC3 as amended by the owner 2026-11-25; Plan 3 Task 4 commits it as the nearest bound). Each case starts from a buffer holding nothing for DAC bits, so "one change" counts that case's edit alone. Staged changes are read from `GET /api/config/pending` through the app, not from the page's copy. Bite proof against the base commit as in Task 2, read per test.
- **Verify:** `scripts/gate.sh .venv/bin/pytest -m e2e tests/e2e/test_channels_and_dac_bits_stage.py -q` prints `exit=0`; the base-commit run shows every test failing on its own assertion, with one named exception: the test that a Manual pick leaves nothing staged holds behavior no plan changes (`pickChannelLayout`), so it passes at the base commit and at every later one, and the report names it as holding existing behavior, with no bite proof owed. Say before each run that it starts chromium and the app. Testing scope: the three layouts, the Manual pick with its typed number, one in-range bits value and the 64 case (one staged change, of 32) are AC3; testing stops there.

### Task 4: In the browser, Output mode shows and stages the mode in force correctly

- **Files:** tests/e2e/test_output_mode_in_force.py
- **Reads:** tests/e2e/test_ordinary_apply.py, tests/support/fake_control.py, hqptuner/api/routes/apply.py
- **Decisions:** D-11, D-12
- **Action:** With SDM in force on the control fake: the Output mode row shows SDM picked; picking SDM leaves `GET /api/config/pending` empty and Apply answering `nothing_staged`; picking PCM stages one change (AC4). Bite proof against the base commit as in Task 2, read per test. The "picking SDM leaves nothing to apply" test passes at the base commit for the wrong reason: there the pick goes out under an empty key and the stage route answers 422 (`hqptuner/static/store/schema.js` `stagedSlot`, `hqptuner/api/routes/pending.py`). Its bite proof is therefore a run against Plan 4 Task 3's commit, where the pick stages and Task 4's drop is not yet in, and it must fail there.
- **Verify:** `scripts/gate.sh .venv/bin/pytest -m e2e tests/e2e/test_output_mode_in_force.py -q` prints `exit=0`; the base-commit run shows the two other tests failing on their own assertions, and the run against Plan 4 Task 3's commit shows the SDM-pick test failing. `scripts/gate.sh make test-e2e` prints `exit=0` (say first it runs the whole browser suite for several minutes). Testing scope: the three AC4 outcomes, one test each; testing stops there.

### Task 5: The owner sees the six controls against the live daemon

- **Reads:** .claude/skills/hand-back/SKILL.md, .claude/task-check.sh, .planning/debug/empty-option-lists.md
- **Action:** Load the `hand-back` skill. Run `bash .claude/task-check.sh` (say first that the rebuild holds cores for minutes), then hand the owner the hand-back URL with the six controls to look at: Output Channels, Output mode, Rate conversion, Remodulator structure, PCM rate conversion, DAC bits. Also name for the owner, as a check to run themselves when the engine is idle, the CONTEXT flag that HQPlayer may refuse or round a tenth-dB value for the four dB settings on restore: stage Startup volume at a value ending in .5, apply, and read it back. No agent applies against the live daemon here. Read every screenshot taken with your own eyes.
- **Verify:** human-verify: at the hand-back URL against the live daemon, each of the six controls shows the daemon's current value, the three conversion lists show their full choices, and the owner reports what the tenth-dB restore read back (AC7). `bash .claude/task-check.sh` passes `make check`, rebuilds `hqptuner:dev` and health-checks `:8090`.

## Notes

- The e2e lane is the AC's own (ci: e2e); a store or rendered test already covers each behavior's logic, and these run the whole path against a real form, which no lower lane does.
- Bite proofs run at the phase base in a temporary worktree removed afterwards; each starts chromium and an app process, recorded by PID and stopped by PID.
