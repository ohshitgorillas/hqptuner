---
phase: 12
plan: 11
depends_on: [8]
requirements:
  - STAT-01
files:
  - hqptuner/static/model/builders/station.js
  - tests/js/model/builders/station.test.js
  - hqptuner/static/store/faceplate/builders/station.js
  - hqptuner/static/store/faceplate/builders/station-checks.js
  - hqptuner/static/store/faceplate/builders/station-data.js
  - hqptuner/static/components/faceplate/builders/StationSteps.js
  - hqptuner/static/components/faceplate/builders/StationBuilder.js
  - hqptuner/static/components/faceplate/builders/StationDevice.js
  - hqptuner/static/components/faceplate/builders/StationOverview.js
  - hqptuner/static/css/builder.css
  - tests/js/store/faceplate-builders/station.test.js
  - tests/js/store/faceplate-builders/station-checks.test.js
  - tests/js/components/faceplate-builders/station.test.js
  - tests/js/components/faceplate-builders/station-steps.test.js
  - tests/js/components/faceplate-builders/station-device.test.js
  - tests/js/components/faceplate-builders/builder.test.js
  - .filepawl.toml
---

# Phase 12: Station builder - Plan 11: The walk of nine steps, the disambiguation page and IPv6 on Device

## Goal

A user can build a station from scratch in the Station builder, change one, and delete one, as `docs/spec/faceplate.md` "Station builder" describes it. This plan turns the ten-step walk Plans 6 to 8 built into the owner's nine steps: USB disambiguation becomes a temporary page after Device, IPv6 becomes a row on the Device page, and the answers a station already holds light the clipped-material question and read in the rail.

## Must be true when done

- The rail and the Overview list Overview and nine steps, Name, Backend, Device, Connection, Output mode, Rates, DAC bits · Gain, Volume, Hardware, with no IPv6 entry and no USB listings entry; each step page reads `Step n of 9`.
- With two listings included, Next on Device reaches the disambiguation page; with one included it does not; once the page's check has run, or a listing is unticked, Next on Device goes straight to Connection and Back from Connection straight to Device; the Device page's own content is never replaced by it.
- The IPv6 question (Yes, No, I don't know) is a row on the Device page of an NAA station and on no other, without HQPlayer's doc sentence; the detection text, its hint and Skip show only under I don't know, and Yes shows Start with its own running line and verdict.
- A station holding an Auto level opens with the clipped-material question answered: −3 dB is No, −6 dB is Yes.
- Volume reads `Adjustable` for Yes and `Fixed, −3 dB` for No at −3 dB in the rail and on the Overview.

## Context

- Locked: D-12 (the nine steps, in order), D-07 (disambiguation is a temporary page after Device, triggered only by two included listings; no rail entry, no Overview row, no step number; the coax and Toslink skip is gone), D-08 (IPv6 a row on Device, NAA only), D-19 (Yes versus I don't know), D-32 (no doc sentence on the IPv6 row), D-27 (clipped-material lit from the Auto level), D-28 (the Volume readings), D-24 (a skipped step says nothing), D-29 (a pick is not a check), D-41 (agent lines marked DRAFT until approved).
- Planner's call (flagged in CONTEXT as unclear): `usbcheck` compares exactly two listings, so the Device step includes at most two; ticking a third unticks the earliest, so the user's latest two stand and none is silently ignored. Put to the owner at hand-back (Plan 15).
- `store/faceplate/builders/station.js` sits at its filepawl allowance (405). It does not grow past it: new store state goes in `station-checks.js` or another builder store module, and growth past the allowance is a blocking question to the owner, not a split. `tests/js/components/faceplate-builders/station-steps.test.js` sits at 796 of the 800-line test cap: tests for a row that moves go with the component that now draws it.
- The Output mode page arrives here with its title and a guide line marked DRAFT and no rows; Plan 12 gives it its control.

## Tasks

### Task 1: The place of the disambiguation page in the walk

- **Files:** hqptuner/static/model/builders/station.js, tests/js/model/builders/station.test.js
- **Reads:** hqptuner/static/model/builders/station.js#STEP_IDS, hqptuner/static/model/builders/station.js#isSkipped, hqptuner/static/model/builders/builder.js#nextStep, docs/spec/testing.md
- **Decisions:** D-12, D-07, D-08, D-24
- **Pins:** tests/js/model/builders/station.test.js
- **Action:** Tests first, run red. Behavior, as pure decisions added beside the walk as it stands: `STEP_IDS`, the step order and the skip rules are not touched here, because the store, the copy and the components read them and change with them in Task 2. Next from Device lands on the disambiguation page when two listings are included and its check has not run, else on Connection; Back from the disambiguation page lands on Device and Next from it on Connection. Back from Connection lands on the disambiguation page while it still applies (two listings included, its check not run), else on Device, so Back retraces the way Next came (planner's call: D-07 places the page after Device and says nothing of Back). Each decision returns one value (`docs/spec/testing.md` rule 17).
- **Verify:** `scripts/gate.sh node --import ./tests/js/support/vendor-resolve.js --test tests/js/model/builders/station.test.js` prints `exit=0`, and the new tests fail on the tree before this task. `scripts/gate.sh make check` prints `exit=0`. Testing scope: Next and Back around Device for one and two listings, before and after the check ran, Back from Connection with two listings included and the check not run landing on the disambiguation page; stop there.

### Task 2: The rail, the Overview and the step pages follow the nine steps

- **Files:** hqptuner/static/model/builders/station.js, tests/js/model/builders/station.test.js, hqptuner/static/store/faceplate/builders/station.js, hqptuner/static/store/faceplate/builders/station-data.js, hqptuner/static/components/faceplate/builders/StationSteps.js, hqptuner/static/components/faceplate/builders/StationBuilder.js, hqptuner/static/components/faceplate/builders/StationOverview.js, tests/js/store/faceplate-builders/station.test.js, tests/js/components/faceplate-builders/station.test.js, tests/js/components/faceplate-builders/station-steps.test.js, tests/js/components/faceplate-builders/station-device.test.js, tests/js/components/faceplate-builders/builder.test.js, .filepawl.toml
- **Reads:** hqptuner/static/model/builders/station.js#STEP_IDS, hqptuner/static/model/builders/station.js#isSkipped, hqptuner/static/store/faceplate/builders/station.js#facts, hqptuner/static/store/faceplate/builders/station.js#railReading, hqptuner/static/components/faceplate/builders/StationSteps.js#StepPage, hqptuner/static/components/faceplate/builders/StationBuilder.js#StationRail, .claude/skills/copy-rules/SKILL.md
- **Decisions:** D-12, D-07, D-08, D-24, D-41
- **Pins:** tests/js/model/builders/station.test.js, tests/js/store/faceplate-builders/station.test.js, tests/js/components/faceplate-builders/station.test.js, tests/js/components/faceplate-builders/station-steps.test.js, tests/js/components/faceplate-builders/station-device.test.js
- **Action:** Load `copy-rules`. Tests first, run red. The two tests in `station-device.test.js` that read USB listings as `Skipped` or applying go with the skip rule they assert; what replaces them is Task 3's and Task 5's. Behavior: the walk's steps are Name, Backend, Device, Connection, Output mode, Rates, DAC bits · Gain, Volume, Hardware, in that order. No step is skipped by backend, listing count or Connection answer any more; the IPv6 and USB listings skip rules and the coax/Toslink rule go, and their tests are deleted with them. Next from the last step and Back from the first still land on the Overview. The model's walk, the store, the copy and the components change in this one task, so no commit leaves a reader of `STEP_IDS` without its step. The rail and the Overview's holds list the nine steps and nothing else; each step page reads `Step n of 9`. The Output mode page exists with its title `Output mode` (the owner's step name) and a guide line written as a proposal and marked `// DRAFT`; its rows come in Plan 12. The IPv6 and USB listings rail readings and skip wiring go. The disambiguation page's drawing and its reach are Task 3's; this task leaves them as Task 1's rules route them. `station.js` (store) stays within its allowance.
- **Verify:** the six touched test files print `exit=0` through `scripts/gate.sh node --import ./tests/js/support/vendor-resolve.js --test <file>`, and the new tests fail on Task 1's tree. `HQPTUNER_CHROMIUM=/usr/lib64/chromium-browser/headless_shell scripts/gate.sh .venv/bin/pytest -m e2e --no-cov -q tests/e2e/fit/test_views_fit_every_format.py` prints `exit=0`. `scripts/gate.sh make check` prints `exit=0`. Testing scope: the order of the nine steps, the walk's two ends, the rail's nine entries with no IPv6 or USB entry, the Overview's nine holds, `Step n of 9`, the Output mode page's title; stop there.

### Task 3: The disambiguation page shows after Device only while it applies

- **Files:** hqptuner/static/store/faceplate/builders/station.js, hqptuner/static/store/faceplate/builders/station-checks.js, hqptuner/static/components/faceplate/builders/StationSteps.js, hqptuner/static/components/faceplate/builders/StationBuilder.js, tests/js/store/faceplate-builders/station.test.js, tests/js/components/faceplate-builders/station.test.js, tests/js/components/faceplate-builders/station-steps.test.js, .filepawl.toml
- **Reads:** hqptuner/static/store/faceplate/builders/station.js#facts, hqptuner/static/components/faceplate/builders/StationSteps.js#usbRow, hqptuner/static/components/faceplate/builders/StationSteps.js#StepPage, hqptuner/static/store/faceplate/builders/station-checks.js#include
- **Decisions:** D-07, D-24
- **Pins:** tests/js/store/faceplate-builders/station.test.js, tests/js/components/faceplate-builders/station.test.js, tests/js/components/faceplate-builders/station-steps.test.js
- **Action:** Tests first, run red. Behavior: Next on Device reaches the disambiguation page under Task 1's rule, and Back from Connection reaches it under the same rule; the page shows the USB listings title, its instruction, Disambiguate, the check's lines and the device it wrote, with no step number, and is reached from no rail entry and no Overview row. It is gone once its check has run or a listing is unticked, and the Device page is never replaced by it. No new word is written. New tests go in `tests/js/components/faceplate-builders/station.test.js`, since `station-steps.test.js` sits at its cap; the USB listings tests that remain in `station-steps.test.js` move with the page if it leaves that file. `station.js` (store) stays within its allowance.
- **Verify:** the touched test files print `exit=0` through `scripts/gate.sh node --import ./tests/js/support/vendor-resolve.js --test <file>`, and the new tests fail on Task 2's tree. Task 2's fit command prints `exit=0`. `scripts/gate.sh make check` prints `exit=0`. Testing scope: Next on Device with one and two listings, Back from Connection with two included before the check ran, the page with no step number, the page gone after its check ran and after an untick, the Device page's content unchanged while two are included; stop there.

### Task 4: The Device step includes at most two listings

- **Files:** hqptuner/static/store/faceplate/builders/station-checks.js, tests/js/store/faceplate-builders/station-checks.test.js
- **Reads:** hqptuner/static/store/faceplate/builders/station-checks.js#include, hqptuner/core/checks/usbcheck.py
- **Decisions:** D-07, D-02
- **Pins:** tests/js/store/faceplate-builders/station-checks.test.js
- **Action:** Tests first, run red. Behavior (the planner's call recorded in Context): ticking a third listing unticks the earliest ticked, so two stay included, the latest two; one included is still written as the station's device and two still leave the device to the disambiguation page. Nothing is refused and no box is disabled. This rule has no owner decision behind it: it is not part of this plan's done claim, and the owner's ruling at Plan 15 Task 3 settles it; a ruling against it sends this task back.
- **Verify:** `scripts/gate.sh node --import ./tests/js/support/vendor-resolve.js --test tests/js/store/faceplate-builders/station-checks.test.js` prints `exit=0`, and the new test fails on Task 3's tree. Testing scope: three ticks leaving the latest two; one and two are already covered; stop there.

### Task 5: The IPv6 question is a row on the Device page of an NAA station

- **Files:** hqptuner/static/components/faceplate/builders/StationDevice.js, hqptuner/static/components/faceplate/builders/StationSteps.js, hqptuner/static/css/builder.css, tests/js/components/faceplate-builders/station-device.test.js, tests/js/components/faceplate-builders/station-steps.test.js
- **Reads:** hqptuner/static/components/faceplate/builders/StationSteps.js#ipv6Row, hqptuner/static/components/faceplate/builders/StationSteps.js#pickIpv6, hqptuner/static/components/faceplate/builders/StationDevice.js#DeviceStep, docs/spec/design-system.md
- **Decisions:** D-08, D-32, D-29, D-01
- **Pins:** tests/js/components/faceplate-builders/station-steps.test.js, tests/js/components/faceplate-builders/station-device.test.js
- **Action:** Tests first, run red. Behavior: the IPv6 question, the wizard's question with Yes, No and I don't know and their check lines, is a row on the Device page shown only while the station's backend is the network one; it has no page of its own. HQPlayer's doc sentence (`Enable/disable IPv6 support. Enabled by default.`) is not printed beside it. Every IPv6 behavior already built holds where it now sits: a pick only selects, Start runs the check whatever is playing, a new station starts on IPv4, a late answer writes nothing. The IPv6 tests move from `station-steps.test.js` to `station-device.test.js` with the row. The Device page still fits at every plate format.
- **Verify:** the two touched test files print `exit=0` through `scripts/gate.sh node --import ./tests/js/support/vendor-resolve.js --test <file>`, and the new tests fail on Task 4's tree. Task 2's fit command prints `exit=0`. `scripts/gate.sh make check` prints `exit=0`. Testing scope: the row present on an NAA station and absent on any other, no doc sentence; the moved tests carry the rest; stop there.

### Task 6: Yes shows Start with its own lines; the detection text shows only under I don't know

- **Files:** hqptuner/static/components/faceplate/builders/StationDevice.js, tests/js/components/faceplate-builders/station-device.test.js
- **Reads:** hqptuner/static/store/faceplate/builders/station-data.js#STATION_COPY, docs/spec/wizard/wizard.md
- **Decisions:** D-19, D-29, D-01
- **Pins:** tests/js/components/faceplate-builders/station-device.test.js
- **Action:** Tests first, run red. Behavior: under I don't know the row shows the detection text, the skip hint, Start and Skip, as now. Under Yes it shows Start alone, no detection text, no hint and no Skip, and Start prints Yes's own running line (`yesRunning`) and then its verdict (`yesGot` or `yesFailed`). Picking Yes still sends nothing; Start still runs whatever is playing. No new word is written.
- **Verify:** `scripts/gate.sh node --import ./tests/js/support/vendor-resolve.js --test tests/js/components/faceplate-builders/station-device.test.js` prints `exit=0`, and the new tests fail on Task 5's tree. Testing scope: Yes without the detection text, hint or Skip and with Start; I don't know with all four; Yes's lines after Start; stop there.

### Task 7: A station holding an Auto level opens with the clipped-material question answered

- **Files:** hqptuner/static/model/builders/station.js, hqptuner/static/store/faceplate/builders/station.js, tests/js/model/builders/station.test.js, tests/js/store/faceplate-builders/station.test.js
- **Reads:** hqptuner/static/model/builders/station.js#openedAsks, hqptuner/static/model/builders/station.js#volumeModeOf, hqptuner/static/store/faceplate/builders/station.js#pick, hqptuner/static/store/schema/options.js#ISO_LEVELS, hqptuner/static/store/schema/gray.js#fixedVolumeMode
- **Decisions:** D-27
- **Pins:** tests/js/model/builders/station.test.js, tests/js/store/faceplate-builders/station.test.js
- **Action:** Tests first, run red. Behavior: as a station opens, new or saved, when its Fixed volume is Auto the clipped-material question comes up answered from the level it holds, −3 dB as No and −6 dB as Yes; any other Fixed volume lights nothing there. Opening this way leaves the copy clean: nothing reads as edited and Save has nothing new to write. A tap changes the answer as before.
- **Verify:** the two touched test files print `exit=0` through `scripts/gate.sh node --import ./tests/js/support/vendor-resolve.js --test <file>`, and the new tests fail on Task 6's tree. `scripts/gate.sh make check` prints `exit=0`. Testing scope: −3 dB lit No, −6 dB lit Yes, Off and Manual lighting nothing, the copy clean after opening; stop there.

### Task 8: Volume reads Adjustable or Fixed with its level

- **Files:** hqptuner/static/store/faceplate/builders/station.js, hqptuner/static/store/faceplate/builders/station-data.js, tests/js/store/faceplate-builders/station.test.js, .filepawl.toml
- **Reads:** hqptuner/static/store/faceplate/builders/station.js#ANSWER, .claude/skills/copy-rules/SKILL.md
- **Decisions:** D-28, D-41
- **Pins:** tests/js/store/faceplate-builders/station.test.js
- **Action:** Load `copy-rules`. Tests first, run red. Behavior: the Volume step reads `Adjustable` for Yes and `Fixed, −3 dB` for No at −3 dB (owner-approved, verbatim, with the minus sign U+2212), in the rail and on the Overview's holds; empty while unanswered. The −6 dB reading and a Manual fixed level's reading have no owner wording: write each as a proposal in the same form and mark it `// DRAFT` for Plan 15's approval. `station.js` (store) stays within its allowance.
- **Verify:** `scripts/gate.sh node --import ./tests/js/support/vendor-resolve.js --test tests/js/store/faceplate-builders/station.test.js` prints `exit=0`, and the new tests fail on Task 7's tree. `scripts/gate.sh make check` prints `exit=0`. Testing scope: Yes reading `Adjustable`, No at −3 dB reading `Fixed, −3 dB`, unanswered empty; the DRAFT readings' words wait for Plan 15; stop there.

## Notes

- Each task's tests land with its behavior (a commit may not carry a failing gate), so this plan carries its own pin edits; no later plan collects them.
- Task 4's at-most-two-listings rule is built but not claimed done: it waits on the owner's answer at Plan 15 Task 3, and no "Must be true" line here asserts it.
- Back from Connection landing on the disambiguation page while it applies (Task 1) is the planner's call; D-07 is silent on Back.
- `make check` and the e2e fit runs pin most of the host's 18 cores for minutes; say so before each runs.
- Recalled: D-07 and D-08 (`phases/12/CONTEXT.md`, phase 12) are the owner's 2026-11-30 rulings this plan implements.
