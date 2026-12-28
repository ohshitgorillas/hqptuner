---
status: testing
phase: 10
fields_version: 1
started: 2026-11-26
updated: 2026-11-27
---

## Items

### 1. Lists show the form's choices
expected: With a served /config form, the Backend, Rate conversion, Remodulator structure and PCM rate conversion lists each show exactly the choices the form lists for backend, sdm_conversion, integrator and pcm_conversion, in the form's order, with the form's current one picked. (ci: e2e)
criterion: AC1
status: pass
first_pass: pass
source: verifier
evidence: tests/e2e/test_settings_list_the_forms_choices.py 4 cases pass at HEAD (16 passed across the three phase e2e files, exit=0); choices_of in hqptuner/core/fieldvalues.py:94-102; store-lane served-choices JS tests pass in make check.

### 2. /api/config serves limits for every number input
expected: GET /api/config over the committed 6.0.4 and 6.2.1 forms serves a field with limits for every number input on /config and /matrix: step 1 for channels, alsa_offset, alsa_bits, alsa_period, net_bits, net_period; step 0.1 for fixed_volume, volume_max, volume_min, defaults_volume; min 0.1, max 10, step 0.1 for both steepness settings. (ci: check)
criterion: AC2
status: pass
first_pass: pass
source: verifier
evidence: tests/api/test_config_reading.py:135-142 and tests/core/test_field_bounds.py:285-321 pass over both real forms; make check exit=0 (/tmp/gate-make-80RxgAOa.log).

### 3. Channels and DAC bits stage real changes
expected: Channels switches between Stereo, 5.1, 7.1 and Manual. Stereo, 5.1 or 7.1 stages one change. Manual puts the current channel count in the box and stages nothing; a change to that number stages one change. DAC bits shows its value; a typed value inside 0 to 32 stages one change; a typed 64 commits as the nearest bound and stages exactly one change of 32, never 64. (ci: e2e)
criterion: AC3
status: pass
first_pass: pass
source: verifier
evidence: tests/e2e/test_channels_and_dac_bits_stage.py 9 cases pass at HEAD, including 64 staging {net_bits: '32'} alone; committed() clamp in hqptuner/static/model/store/bounds.js.

### 4. Output mode shows and stages the mode in force
expected: With SDM in force, Output mode shows SDM picked; picking SDM leaves nothing to apply; picking PCM stages one change. (ci: e2e)
criterion: AC4
status: pass
first_pass: pass
source: verifier
evidence: tests/e2e/test_output_mode_in_force.py 3 cases pass at HEAD: SDM lit, PCM-then-SDM leaves {} and apply refused nothing_staged, PCM stages {mode.value: '1'}.

### 5. Every shown setting is served or named unread
expected: For every setting the page shows, /api/config either serves the field or names it in its unread list with a reason. With a form that carries no ALSA backend, no ALSA row shows and no ALSA setting is in the unread list. (ci: check)
criterion: AC5
status: pass
first_pass: pass
source: verifier
evidence: tests/api/test_config_reading.py:183-194 catalog sweep and tests/core/test_field_unread.py:73-98 backend gating pass; JS test_a_daemon_without_alsa_shows_no_alsa_group_under_combo passes; make check exit=0.

### 6. Limit and choice tests read the real forms
expected: The limit and choice tests parse tests/support/fixtures/config-form-6.0.4.html, matrix-6.0.4.html and the captured 6.2.1 pair through parse_config_form and parse_matrix_form, and scripts/gate.sh make check prints exit=0. (ci: check)
criterion: AC6
status: pass
first_pass: pass
source: verifier
evidence: Four committed real forms read through tests/support/realforms.py; `scripts/gate.sh make check` -> exit=0 log=/tmp/gate-make-80RxgAOa.log.

### 7. Six debug-note controls show the daemon's values on the live page
expected: At the hand-back URL against the live daemon, Channels, Output mode, Rate conversion, Remodulator structure, PCM rate conversion and DAC bits each show the daemon's current value. (human-verify: needs the live page at the hand-back URL)
criterion: AC7
status: pass
first_pass: pass
source: model
evidence: tests/e2e/settings/test_no_setting_shows_blank.py at dcffd125: every drawer row on show holds a value against the fake serving the real 6.2.1 forms (`scripts/gate.sh .venv/bin/pytest -m e2e` -> exit=0, 62 passed and 17 passed runs); red with noise_filter value removed. The six named controls are also covered by test_settings_list_the_forms_choices, test_channels_and_dac_bits_stage and test_output_mode_in_force. No automated check runs against the live daemon; a read-only browser read of the live page on 2026-11-26 found a value in all 37 rows on show.
severity: minor
cause: No automated check exists for the live page at the hand-back URL. The recorded pass rests on the owner's look (records/reports/plan-5.md:13), and under the testing policy a person does not certify a required item. The 16 browser tests cover these controls against the fake serving the real 6.2.1 form, not the live daemon.
fix: dcffd125, retest

### 8. A setting off the loaded chain shows its File value
expected: While SDM is loaded, /api/config serves filter1x, filter and dither with show: file, lane: restore, restarts: true and their file values, and the page shows those values instead of blanks.
status: pass
first_pass: pass
source: verifier
evidence: off_chain in hqptuner/core/fieldvalues.py:34-41 applied at hqptuner/core/fieldreadings.py:101-104; tests/core/test_field_readings.py off-chain cases pass in make check; filter1x, filter and dither all carry chain=Chain.PCM in hqptuner/fields/register.py.

### 9. A setting the daemon reports is served even when its limits are incomplete
expected: GET /api/config serves the value of every setting the daemon reports; volume, whose VolumeRange gives min and max and no step, is among fields and not withheld.
status: pass
first_pass: fail
source: model
evidence: test_a_volume_range_without_a_step_steps_by_half_a_decibel passes in `scripts/gate.sh make check` -> exit=0 log=/tmp/gate-make-R9DYuh6f.log; after rebuild at dcffd125, GET :8090/api/config serves volume with bounds {min -12.0, max 0.0, step 0.5} and unread no longer names it.
severity: major
cause: hqptuner/fields/register.py:352-353 builds volume's limits selector as BoundsSelector("volume_range", row.name) with no stated step, and _STATED (register.py:339-343) gives the 0.1 dB step to fixed_volume, volume_max, volume_min and defaults_volume but omits volume. VolumeRange reports min and max only (live: min -12, max 0), so fieldvalues._bounds returns None and /api/config names volume unread, limits_incomplete. Same cause as D-02, one setting missed.
fix: 0594d338, retest

## Summary

total: 9
passed: 9
failed: 0
pending: 0
skipped: 0
blocked: 0
reworked: 1
