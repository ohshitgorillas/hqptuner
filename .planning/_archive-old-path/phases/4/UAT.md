---
status: testing
phase: 4
fields_version: 1
started: 2026-12-08
updated: 2026-12-08
---

## Items

### 1. Simplified shows HF filter words
expected: Engine listing the 6.3 HF filters, Option style Simplified: the Output tab HF filter select shows 18k lp, 18k mp, 20k lp, 20k mp as "18k linear phase", "18k minimum phase", "20k linear phase", "20k minimum phase", in full in the closed select
criterion: AC1
status: pass
first_pass: fail
source: model
evidence: At 35f06bc9, HQPTUNER_CHROMIUM=/usr/lib64/chromium-browser/headless_shell scripts/gate.sh .venv/bin/pytest -m e2e --no-cov -q tests/e2e/test_hffilter_closed.py -> 1 passed: on the fake's 6.3 list, Simplified, 1280 px, the closed HF select reads the overlay's '20k mp' words on one line inside the box. Red with the .field.plain rule removed (assert False at the fit check). Full make test-e2e: 109 passed; make check exit=0. Words for 18k lp, 18k mp, 20k lp, 20k mp pinned by tests/js/store/narrow/plainnames-hffilter.test.js.
reported: behavior unproven: the words and the `plain` width class are tested, but no automated check exercises the 'in full in the closed select' half of AC1; nothing measures that the closed HF select renders '20k minimum phase' unclipped
severity: minor
cause: No automated check observes the rendered width. The code path looks right: in Simplified, Field.js widthClasses adds `plain` when the engine lists an overlay name, and combobox.css `.field.plain .dd-box` fills the column up to --w-select (28rem), far above a 17-character label. But the tests stop at the store lane (label string and `plain` class token); jsdom cannot measure clipping, and the lowest lane that can (docs/testing.md rule 15) is the browser suite, tests/e2e, which the required CI job `e2e` runs. No e2e test covers the HF select, so 'in full in the closed select' is unproven, not shown broken.
fix: 35f06bc9, retest

### 2. Standard shows engine HF names
expected: Engine listing the 6.3 HF filters, Option style Standard: the HF filter select shows the engine's own names unchanged
criterion: AC2
status: pass
first_pass: pass
source: verifier
evidence: decorateOptions identity and raw plainClosedLabel when the pref is Standard (plainnames.js:130-131); test_pref_off_returns_the_input_options_untouched and test_plain_closed_label_reads_the_raw_label_when_standard green in the full gate run

### 3. Each 6.3 HF option has its own description
expected: Engine listing the 6.3 HF filters: the four new filters show the D-06 texts verbatim, and none, 30k, 40k, 50k, 2x, 4x, 8x show today's text
criterion: AC3
status: pass
first_pass: pass
source: verifier
evidence: settings.json keyed by engine name, D-06 texts verbatim (string-equality check True), other texts unchanged; prose.js config_name lookup; tests/js/store/live/prose-hffilter.test.js 4/4 pass

### 4. 6.2 HF list unchanged
expected: Engine listing the 6.2 HF filters (20k at value 1): the HF filter select shows the same names and descriptions as before, in both option styles
criterion: AC4
status: pass
first_pass: pass
source: verifier
evidence: 20k text kept, other 6.2 names keep their texts; test_a_62_option_named_20k_reads_the_20k_prose and test_the_hf_field_keeps_its_compact_width_on_a_6_2_list_when_simplified pass; partial overlay leaves unknown names raw and in engine order

### 5. Live snapshots hold no HF filter
expected: A live snapshot taken with any HF filter engaged holds no junk_filter, and applying a snapshot saved before the change (with junk_filter) leaves the engaged HF filter as it was
criterion: AC5
status: pass
first_pass: pass
source: verifier
evidence: snapshot.py live_snapshot drops junk_filter; livepreset.py:223 pops it on apply; test_a_snapshot_holds_no_hf_filter, test_an_older_snapshot_leaves_the_engaged_hf_filter_as_it_is, test_an_older_snapshot_still_applies_its_other_settings pass on the fake 6.3 list

### 6. Changelog line verbatim
expected: CHANGELOG.md [Unreleased] ### Added holds the D-10 line verbatim, and no other line for this phase
criterion: AC6
status: pass
first_pass: pass
source: verifier
evidence: CHANGELOG.md [Unreleased] ### Added holds exactly the D-10 line; the phase diff adds no other changelog line

### 7. LIVE page HF select shows words in Simplified
expected: Engine listing the 6.3 HF filters, Option style Simplified: the LIVE page HF filter select lists 18k lp, 18k mp, 20k lp, 20k mp in the owner's words
status: pass
first_pass: pass
source: verifier
evidence: model.js junkOptions decorates the LIVE HF options; View.js:141 closed label through plainClosedLabel; test_the_live_hf_options_carry_the_overlays_leaf_as_display_when_simplified passes

## Summary

total: 7
passed: 7
failed: 0
pending: 0
skipped: 0
blocked: 0
reworked: 1
