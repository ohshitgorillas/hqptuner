---
phase: 10
plan: 1
requirements: []
files:
  - tests/support/fixtures/config-form-6.2.1.html
  - tests/support/fixtures/matrix-6.2.1.html
  - hqptuner/fields/model.py
  - hqptuner/fields/register.py
  - hqptuner/core/fieldvalues.py
  - tests/core/test_field_bounds.py
  - tests/core/test_field_readings.py
  - tests/api/test_config_reading.py
  - tests/fields/test_read_descriptors.py
  - .filepawl.toml
---

# Phase 10: Settings show their values and choices - Plan 1: Every number setting carries its limits

## Goal

Every setting shows its current value and its full list of choices, and picking one stages a real change. This plan makes every number setting HQPlayer's forms carry reach the page with limits, measured against HQPlayer's real 6.0.4 and 6.2.1 forms.

## Must be true when done

- HQPlayer 6.2.1's own `/config` and `/matrix` forms sit in the repo beside the 6.0.4 pair, read once from the running daemon, never written to it.
- Over each real form, `GET /api/config` serves Channels, Channel offset, DAC bits and Buffer time for ALSA and Network with min and max from the form and step 1 (D-01).
- Over each real form, the volume limits, Fixed volume level and Startup volume are served with the form's min and max and step 0.1 (D-02), and both loudness steepness settings with min 0.1, max 10 and the form's step 0.1 (D-03).
- A limit the form does give always wins over a stated one; a setting with no stated limit and an incomplete form (Gain compensation, live volume) still gets none.
- The limit tests take their limits from the committed real forms, so a form without a step can no longer pass unnoticed (D-13).

## Context

- Today `_bounds` in `hqptuner/core/fieldvalues.py` returns None unless min, max and step are all on the form, and `_field` in `hqptuner/core/fieldreadings.py` then drops the field; the real forms carry no step on 10 config inputs and no min or max on the two steepness inputs.
- The stated limits live with the register (`BoundsSelector` in `hqptuner/fields/model.py`, `_bounds` in `hqptuner/fields/register.py`), the one place the server already says where each field's limits come from.
- Out: `asio_*` and `wasapi_*` stated steps (deferred with the Windows rows); `nblocks`, `cuda_dev`, `cuda_cdev` (D-08); the `volume` field, whose `VolumeRange` carries no step (`docs/spec/protocol.md` "Volume commands"), so it stays unserved and Plan 2 names it.

## Tasks

### Task 1: Capture HQPlayer 6.2.1's real forms

- **Files:** tests/support/fixtures/config-form-6.2.1.html, tests/support/fixtures/matrix-6.2.1.html
- **Reads:** hqptuner/conf/httpconf.py#HttpConfigClient, hqptuner/conf/httpconf.py#get_config, hqptuner/conf/httpconf.py#get_matrix, .claude/skills/live-daemon/SKILL.md, tests/support/fixtures/config-form-6.0.4.html
- **Decisions:** D-14
- **Action:** Load the `live-daemon` skill and the host skill first. Read the running daemon's `/config` and `/matrix` pages once each, as raw HTML, through `HttpConfigClient` (its `_get` is the read that returns the raw body; reach it from a throwaway script kept under `${CLAUDE_SCRATCH:-/tmp}`, never committed, so no production code changes). Credentials come from `hqpcreds` (`set -a; source hqpcreds; set +a`). These are GET reads only: no POST, no `/config/*` write route, no 4321 setter. Write the two bodies byte for byte as the two fixture files beside the 6.0.4 pair. Before saving, check each body for anything secret beyond the hqplayerd management pair (which repo rules say is not secret) and replace it with a placeholder if found; device and host names stay, as the 6.0.4 fixtures keep them. Record in the commit message the daemon release the forms came from.
- **Verify:** Both files exist and are tracked. `.venv/bin/python -c` parsing `config-form-6.2.1.html` with `parse_config_form` prints 3, 8 and 14 options for `sdm_conversion`, `integrator` and `pcm_conversion`, and a `channels` input with a min and a max and no step; parsing `matrix-6.2.1.html` with `parse_matrix_form` prints `post_loudness_lowsteep` with step 0.1 and no min or max. `git diff --stat` for the task touches no file under `hqptuner/`. Testing scope: this task adds data only; the parse print is sufficient evidence, and the tests that read these files come in Tasks 2 and 3.

### Task 2: Stated limits fill in where the form is silent

- **Files:** hqptuner/fields/model.py, hqptuner/fields/register.py, hqptuner/core/fieldvalues.py, tests/core/test_field_bounds.py, tests/api/test_config_reading.py, .filepawl.toml
- **Reads:** hqptuner/core/fieldvalues.py#_bounds, hqptuner/core/fieldvalues.py#bounds_of, hqptuner/fields/model.py#BoundsSelector, hqptuner/fields/register.py#_bounds, hqptuner/core/fieldreadings.py#_field, tests/api/test_config_reading.py#config_app, docs/spec/testing.md
- **Decisions:** D-01, D-02, D-03, D-05, D-13
- **Pins:** tests/core/test_field_bounds.py, tests/core/test_field_readings.py, tests/api/test_config_reading.py
- **Action:** Let the register state, per field, a limit that applies only where the daemon's form gives none: step 1 for `channels`, `alsa_offset`, `alsa_bits`, `alsa_period`, `net_bits`, `net_period` (D-01); step 0.1 for `fixed_volume`, `volume_max`, `volume_min`, `defaults_volume` (D-02); min 0.1 and max 10 for `post_loudness_lowsteep` and `post_loudness_highsteep` (D-03, the catalog's values in `hqptuner/static/store/schema/postprocess.js`). Carry it on the bounds selector the register already builds in `_bounds`, so the register stays the one table of where limits come from. Make `bounds_of` take each of min, max and step from the current form where the form gives it, and the stated value only where it does not; a field still gets no limits while any of the three is missing after that, and none while its source is unread or stale, exactly as now. No other field gains a stated limit: `gain_comp`, the `asio_*` and `wasapi_*` rows, `volume` and the hardware rows keep today's rule. Write the tests first and show them red against the unchanged code (`docs/spec/testing.md` rule 8): over each committed real form (`config-form-6.0.4.html`, `matrix-6.0.4.html` and Task 1's 6.2.1 pair, read through `parse_config_form` and `parse_matrix_form`), `GET /api/config` serves every number input on `/config` and `/matrix` with limits, and the twelve named fields carry the AC2 values (D-13). Add whichever proof the test writer judges needed that a form's own step still beats a stated one. The existing `test_incomplete_form_evidence_withholds_previously_available_bounds` and `test_numeric_setting_waits_for_complete_daemon_bounds` still hold for `gain_comp`, which has no stated limit, and stay unedited here (D-05 allows their change; they do not need one). If `tests/api/test_config_reading.py` pins a field count or key set that the newly served fields change, that pin moves with this behavior and the report names it. Run `filepawl accept` without asking if filepawl prints it.
- **Verify:** `scripts/gate.sh .venv/bin/pytest tests/core/test_field_bounds.py tests/api/test_config_reading.py -q` prints `exit=0`; the same new tests run against the pre-change `hqptuner/` (tests kept, no bare `git stash`) fail on `channels`, the dB fields and the steepness fields being absent. `scripts/gate.sh make check` prints `exit=0`, then `bash .claude/task-check.sh` rebuilds `hqptuner:dev` and health-checks `:8090`, as the repo rule asks after an edit to `hqptuner/` (say first that the rebuild holds cores for minutes). Testing scope: outcomes are twelve fields gaining limits and the form's own value winning; the composition sweep over four real forms covers AC2 at the REST lane, the gain_comp cases already cover the unchanged rule, and one form-wins case is sufficient; testing stops there.

### Task 3: The limit tests read HQPlayer's real forms

- **Files:** tests/core/test_field_bounds.py, tests/core/test_field_readings.py
- **Reads:** tests/core/test_field_bounds.py#take_form, tests/core/test_field_readings.py#readings_of, docs/spec/testing.md
- **Decisions:** D-05, D-13
- **Pins:** tests/core/test_field_bounds.py, tests/core/test_field_readings.py
- **Action:** Every existing test in these two files that takes limits from a form takes them from the committed real forms through `parse_config_form` and `parse_matrix_form`, not from the hand-written `FORM_LIMITS` and `OTHER_LIMITS` inputs (D-13). A test whose subject is a change of limits (a reread with a new max, a step removed, a min removed) varies the real form's own markup for that field and keeps its subject; a test whose expected values came from the hand-written input takes the real form's values instead. Each test keeps the behavior it guards (its `# Break:` line): this is a change of input source, not of what is asserted. `test_incomplete_form_evidence_withholds_previously_available_bounds` keeps `gain_comp`, the real form's one config number with all three limits, so it still proves a missing limit withholds bounds for a field with no stated one (D-05). `test_unrelated_form_constraints_cannot_supply_an_unbounded_descriptor` may keep a hand-written input only where its subject is a field the real form never carries (`nblocks`, `cuda_dev`); say so in its comment. A test that goes red after the change of source is a found defect: stop and report it, never edit its assertion.
- **Verify:** `grep -n 'step=\"2\"\|FORM_LIMITS\|OTHER_LIMITS' tests/core/test_field_bounds.py tests/core/test_field_readings.py` prints nothing. `scripts/gate.sh .venv/bin/pytest tests/core/test_field_bounds.py tests/core/test_field_readings.py -q` prints `exit=0` with the same test count as before the task. `scripts/gate.sh make check` prints `exit=0`; no image rebuild, since the task edits test files only. Testing scope: no behavior changes; the existing tests are the coverage and the real-form source is the whole change; no test is added.

## Notes

- Caller-side delta: none outside the register and `bounds_of`; `bounds_of` has two callers (`_field` in `hqptuner/core/fieldreadings.py` and the tests).
- Deviation from the plan-graph "pins in one last plan" rule: repo rules write tests first in the task that changes the behavior and never commit a failing gate, so each pin moves with its behavior.
- `.filepawl.toml` is declared only so a `filepawl accept` the gate prints can land.
