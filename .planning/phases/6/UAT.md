---
status: testing
phase: 6
fields_version: 1
started: 2026-12-10
updated: 2026-12-10
---

## Items

### 1. Max pre-ringing shows the configured ringlimit
expected: With <matrix ringlimit="X"> in HQPlayer's config the matrix General card's Max pre-ringing control shows X; with no ringlimit it is blank
criterion: AC1
status: pass
first_pass: pass
source: model
evidence: `scripts/gate.sh make check` -> exit=0 (pytest 3594 passed; JS 4952 pass 0 fail); tests/js/components/matrix/ringlimit.test.js 'the control shows the ringing limit the config file carries' (12.375) and 'with no ringing limit in the config the page's value is not the baseline' (blank), tests/matrix/test_ringlimit_field.py read tests pass

### 2. Applying a value writes ringlimit
expected: Entering a value from -1 to 1000 and applying writes ringlimit with that value on <matrix> in HQPlayer's config
criterion: AC2
status: pass
first_pass: pass
source: model
evidence: `scripts/gate.sh make check` -> exit=0 (pytest 3594 passed; JS 4952 pass 0 fail); test_an_applied_ringlimit_lands_on_the_running_matrix (stage 0.875, apply, read back 0.875) and JS 'an entered ringing limit is staged under matrix_ringlimit' pass; schema bounds min -1 max 1000 step 0.001 at hqptuner/static/store/schema/postprocess.js:310-312

### 3. Other matrix writes keep a set ringlimit
expected: With ringlimit set, changing another matrix setting, editing a pipeline, editing post-processing, and switching or materializing a matrix profile each leave ringlimit at the same value
criterion: AC3
status: pass
first_pass: pass
source: model
evidence: `scripts/gate.sh make check` -> exit=0 (pytest 3594 passed; JS 4952 pass 0 fail); tests/matrix/test_ringlimit_survival.py setting change, pipeline edit, post-processing edit, profile materialize each read back ringlimit=3.125 unchanged. Profile switch is daemon-side 4321 MatrixSetProfile (hqptuner/api/routes/matrix/matrix.py:177-191); HQPTuner's own config write on a switch is the staged materialize, covered

### 4. Other matrix writes add no ringlimit
expected: With no ringlimit in the config, the same writes add none
criterion: AC4
status: pass
first_pass: pass
source: model
evidence: `scripts/gate.sh make check` -> exit=0 (pytest 3594 passed; JS 4952 pass 0 fail); same four survival tests parametrized ringlimit=None read back None

### 5. Tooltip is the manual text verbatim
expected: The control's tooltip is the manual §7 p. 46 text from D-05, verbatim
criterion: AC5
status: pass
first_pass: pass
source: model
evidence: python json compare of hqptuner/data/settings.json matrix_ringlimit.tooltip against the D-05 text -> True

### 6. Changelog line and green make check
expected: CHANGELOG.md [Unreleased] ### Added holds the D-10 line and no other line for this phase; make check is green; existing tests unedited except the MATRIX_KEYS and MATRIX_GLOBALS additions
criterion: AC6
status: pass
first_pass: pass
source: model
evidence: `scripts/gate.sh make check` -> exit=0 (pytest 3594 passed; JS 4952 pass 0 fail); CHANGELOG.md:11 under [Unreleased] ### Added is the D-10 line, the only CHANGELOG line added since 951a768c^; git diff 951a768c^..HEAD -- tests/ edits existing tests only at tabmap.test.js (+matrix_ringlimit) and test_live_forms.py (MATRIX_GLOBALS +ringlimit); test_release_preflight.py change is cdfbc447 (triviajudge off), not this phase

### 7. Clearing the control removes ringlimit
expected: Clearing a set Max pre-ringing control and applying removes ringlimit from <matrix>; no ringlimit="" is ever written
criterion: AC7
status: pass
first_pass: pass
source: model
evidence: `scripts/gate.sh make check` -> exit=0 (pytest 3594 passed; JS 4952 pass 0 fail); test_clearing_ringlimit_removes_it_from_the_live_matrix and ..._on_a_matrix_without_one_adds_none pass; throwaway API test (stage 0.875, apply, stage "", apply, read back) -> 1 passed, file deleted; _clear_ringlimit drops the attribute (hqptuner/conf/presetconf.py:213-223)

### 8. Matrix spec documents ringlimit
expected: docs/matrix-spec.md documents ringlimit in its <matrix> attribute table
criterion: AC8
status: pass
first_pass: pass
source: model
evidence: docs/matrix-spec.md:95 row `| Max pre-ringing | number, -1 to 1000, step 0.001, no unit | ringlimit (6.3 and later) | <matrix ringlimit> |`, plus :85

### 9. Owner sees the Max pre-ringing control
expected: In the matrix General card, after IIR to FIR, a Max pre-ringing number field shows, sized and aligned like its neighbors, with the manual tooltip
status: pass
first_pass: fail
reported: I see a description, good
severity: major
cause: No description: the matrix_ringlimit schema entry carries hoverNote: true (hqptuner/static/store/schema/postprocess.js:305), so Field.js:261 renders no inline .field-note and the manual text reaches only the hover title (Field.js:243-244); its neighbour matrix_expand_hf, a plain entry, shows its prose inline while Setting descriptions is on. Plan 2 Task 2 chose hoverNote reading D-05's 'tooltip' literally, and ringlimit.test.js's last test pins hover-only. No unit: by design, D-02/D-03 ship none because HQPlayer's own field has none and neither the readme (:827 'maximum pre-ringing length') nor the manual ('in time') names one, so any unit label is owner copy on an undocumented fact.
fix: e3fcc394, retest

## Summary

total: 9
passed: 9
failed: 0
pending: 0
skipped: 0
blocked: 0
reworked: 1
