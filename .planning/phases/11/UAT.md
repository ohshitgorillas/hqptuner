---
status: testing
phase: 11
fields_version: 1
started: 2026-11-27
updated: 2026-11-27
---

## Items

### 1. Source header carries the moved switches
expected: The Source section's header row shows, after the hairline and before Display, an inline switch for Range and for Frequency span at every size, and for Meters, Levels floor and VU reference where the row holds them (plate width from 1268 px slim meter, 1356 px full meter, per the plan-1 deviation on D-01) and under the rule the Display popover used (D-06). They show with a stream playing and with none. (ci: check)
criterion: AC1
status: pass
first_pass: pass
source: verifier
evidence: Page.js:76 mounts SourceSwitches after the hairline (Page.js:60), before DisplayButton. DisplayOptions.js:198-208 gates on metersOnHeader()/sourceMeters(). source-head.test.js covers no stream and a stream at every format and at the 1268/1356 boundaries: 83/83 named JS tests pass, make check exit=0.

### 2. A header pick writes the same setting
expected: A pick on each of the five header switches writes the same setting its Display popover row wrote, and the spectrum or meter follows it. (ci: check)
criterion: AC2
status: pass
first_pass: pass
source: verifier
evidence: Header switches call the same five setters the removed popover rows called. source-head.test.js pick/lit tests pass for Range, Frequency span, Meters, Levels floor and VU reference. The store suites meter.test.js and meter-span.test.js pass for what those settings drive.

### 3. Display popover keeps only its own rows
expected: The Display popover holds Spectrum style, Colors and Spectrum delay, and no row for Range, Frequency span or Range buttons; Meters, Levels floor and VU reference appear in it only where the header row cannot hold them. (ci: check)
criterion: AC3
status: pass
first_pass: pass
source: verifier
evidence: DisplayOptions() holds Spectrum style, Colors, MeterFields only when !metersOnHeader(), and Delay. display.test.js asserts the field lists at each format and at Auto widest-slim; it passes.

### 4. No corner Range keys on the spectrum
expected: The spectrum shows no +/- Range keys in its corner at any display format. (ci: check)
criterion: AC4
status: pass
first_pass: pass
source: verifier
evidence: RangeControl, rangeSteps, .mzoom, --tap and rangeButtons are removed, and a grep of hqptuner/ is clean. meter-rangebuttons.test.js seeds the stored 'shown' value and finds no keys at compact, normal and expanded; it passes.

### 5. Source header is one row at every required size
expected: At 1133x744, 1180x820, 1180x916 and 1366x1024, with the most header switches that size can show, the Source header is one row: no switch wraps to a second line and none is clipped. (ci: e2e)
criterion: AC5
status: pending_ci
job: e2e
commit: 640c9d091ec97d4ed565242a702ae9ab7c87b6fd
first_pass: fail
source: model
evidence: The criterion names the required CI job e2e, which has not run on this commit; `make check` deselects e2e-marked tests. HEAD moved from 1ed4ab29 to 640c9d091ec97d4ed565242a702ae9ab7c87b6fd by a docs commit touching only .planning/phases/11 (UAT.md and records); no code changed. This session's suite run: `scripts/gate.sh make check` -> `exit=0` (log /tmp/gate-make-RpN1MffB.log). Earlier local run of the test itself: `scripts/gate.sh .venv/bin/pytest -m e2e tests/e2e/fit/test_source_header_holds_one_row.py -q` -> `exit=0`, `13 passed`.
reported: behavior unobserved: no check run in this verification exercises it. The test that does is e2e-marked, so the suite command deselects it, and it needs a spawned server, which the verifier may not start. The CI e2e job has not run on this commit.
severity: major

### 6. Faceplate spec matches the header
expected: docs/spec/faceplate.md states which options sit on the Source header and which stay in Display, and no longer describes the corner Range keys.
criterion: AC6
status: pass
first_pass: pass
source: verifier
evidence: docs/spec/faceplate.md Source bullet lists the header options in order with their size rule, and Display's contents. The corner Range keys paragraph is deleted, and a grep for 'Range keys' is clean.

### 7. Owner sees the options on the SOURCE line
expected: At the hand-back URL, at Compact, Normal and Expanded, the owner sees the options on the line with SOURCE and each one working. (human-verify: needs owner's eyes)
criterion: AC7
status: pass
first_pass: pass
source: verifier
evidence: records/reports/plan-1.md:15: task-check exit=0 on d14821dc, owner answered "looks good" at the hand-back URL. No hqptuner/ change since d14821dc.

### 8. ROADMAP criterion 1 and the shipped header differ at Compact and Normal
expected: behavior differs from the contract text: at Compact and Normal, Meters, Levels floor and VU reference are in Display, not on the SOURCE line. The owner's mid-phase ruling allows this, but the ROADMAP criterion was never amended to match.
origin: verifier
status: pass
first_pass: fail
source: model
evidence: `grep -n '^1\. Range and Frequency span' .planning/ROADMAP.md` -> line 181: "1. Range and Frequency span show above the spectrum on the same line as SOURCE at every size; Meters, Levels floor and VU reference join them where the line holds them and sit in Display where it does not." That matches hqptuner/static/model/gauges/meter/meters.js:24 (HEADER_HOLDS_FROM = { slim: 1268, full: 1356 }). Fixed in 1ed4ab29.
reported: behavior differs from the contract text: at Compact and Normal, Meters, Levels floor and VU reference are in Display, not on the SOURCE line. The owner's mid-phase ruling allows this, but the ROADMAP criterion was never amended to match.
severity: minor
cause: The code matches the owner's mid-phase ruling (SUMMARY.md Deviations; CONTEXT.md D-01 and D-13 correction notes); the contract text was never amended. .planning/ROADMAP.md:181 still says the named options show on the SOURCE line with no size condition, while hqptuner/static/model/gauges/meter/meters.js:24 holds the meter group on the header only from 1268 px (slim) or 1356 px (full). A documentation gap, not a code defect.
fix: 1ed4ab29, retest

## Summary

total: 8
passed: 7
failed: 0
pending: 0
pending_ci: 1
skipped: 0
blocked: 0
reworked: 2
