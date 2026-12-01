---
phase: 12
plan: 14
depends_on: [13]
requirements:
  - STAT-01
files:
  - hqptuner/static/store/faceplate/builders/station-data.js
  - hqptuner/static/components/faceplate/builders/StationOverview.js
  - hqptuner/static/components/faceplate/builders/StationSteps.js
  - hqptuner/static/components/faceplate/builders/StationDevice.js
  - hqptuner/static/store/faceplate/builders/station.js
  - hqptuner/static/css/builder.css
  - tests/js/components/faceplate-builders/station.test.js
  - tests/js/components/faceplate-builders/station-steps.test.js
  - tests/js/components/faceplate-builders/station-backend.test.js
  - tests/js/components/faceplate-builders/station-device.test.js
  - tests/js/components/faceplate-builders/station-connection.test.js
  - tests/js/store/faceplate-builders/station.test.js
  - hqptuner/static/components/faceplate/Header.js
  - hqptuner/static/components/faceplate/builders/SnapshotBuilder.js
  - hqptuner/static/components/faceplate/builders/ProfileOverview.js
  - hqptuner/static/components/faceplate/builders/ProfileSteps.js
  - hqptuner/static/components/faceplate/page/MatrixProfile.js
  - docs/spec/faceplate.md
  - docs/spec/state.md
  - docs/spec/api.md
  - .filepawl.toml
---

# Phase 12: Station builder - Plan 14: The owner's copy on the pages decided for it

## Goal

A user can build a station from scratch in the Station builder, change one, and delete one, as `docs/spec/faceplate.md` "Station builder" describes it. This plan lands the owner's 2026-11-30 copy character for character on the page decided for each line, and makes the three builder titles read the same way everywhere.

## Must be true when done

- The Overview opens with the owner's three-paragraph greeting, and the HQPTuner Tips line sits beside Matrix profiles; the Overview fits at every plate format.
- "We'll start by..." is on the Name step and the Combo paragraph on the Backend step; neither is on the Overview.
- The Device step carries the owner's two paragraphs; the Connection step's answers are each a label over a line, in the owner's words.
- The titles read "Station Builder", "Profile Builder" and "Snapshot Builder" on every page title, header button, close label and spec line.

## Context

- Locked: D-36 (the greeting, three paragraphs, verbatim, in place of `STATION_COPY.intro`), D-37 (moved lines: "We'll start by..." to Name, Combo to Backend, Tips to the Overview beside Matrix profiles; the device line moved in Plan 13), D-38 (Device copy in place of `deviceMore`), D-39 (Connection labels with a line beneath), D-40 (titles), D-41.
- Every owner line lands character for character, its quotes, commas and the `//` paragraph breaks as separate paragraphs; the owner's text is quoted in CONTEXT D-36 to D-39 and `.planning/CAPTURE.md`. Flags for the owner, shipped as written until they rule (Plan 15 lists them): "in the HQPlayer's" in the greeting; "AES/EBU" dropped from the coax label; no final period on the Toslink line; the Combo paragraph saying "wizard"; "Snapshot Builder" though the owner named only Station and Profile.
- Load `copy-rules` before every task here. No line is shortened to make a page fit.

## Tasks

### Task 1: The Overview greets with the owner's three paragraphs

- **Files:** hqptuner/static/store/faceplate/builders/station-data.js, hqptuner/static/components/faceplate/builders/StationOverview.js, hqptuner/static/css/builder.css, tests/js/components/faceplate-builders/station.test.js
- **Reads:** hqptuner/static/components/faceplate/builders/StationOverview.js#StationOverview, hqptuner/static/store/faceplate/builders/station-data.js#STATION_COPY, .claude/skills/copy-rules/SKILL.md, docs/spec/design-system.md, tests/e2e/fit/test_views_fit_every_format.py
- **Decisions:** D-36, D-41
- **Pins:** tests/js/components/faceplate-builders/station.test.js
- **Action:** Tests first, run red. Behavior: the Overview opens with the owner's greeting, the three paragraphs of D-36 verbatim and nothing before them but the title row and the restart line where it applies; the wizard's intro paragraphs are no longer on the Overview. The Overview fits whole at every plate format, the restart line showing included, in the design system's terms: no fit exemption, no skip-list entry, no shortened copy. Plan 8 Task 5 left the Overview at zero slack at Compact, so expect the layout to move.
- **Verify:** `scripts/gate.sh node --import ./tests/js/support/vendor-resolve.js --test tests/js/components/faceplate-builders/station.test.js` prints `exit=0`, and the new tests fail on the tree before this task. `HQPTUNER_CHROMIUM=/usr/lib64/chromium-browser/headless_shell scripts/gate.sh .venv/bin/pytest -m e2e --no-cov -q tests/e2e/fit/test_views_fit_every_format.py` prints `exit=0`. `scripts/gate.sh make check` prints `exit=0`. The report gives the Overview's measured slack at Compact with and without the restart line. Testing scope: the greeting first and whole, the old intro absent; fit is the e2e's; stop there.

### Task 2: The HQPTuner Tips line moves from the Name step to beside Matrix profiles on the Overview

- **Files:** hqptuner/static/store/faceplate/builders/station-data.js, hqptuner/static/components/faceplate/builders/StationOverview.js, hqptuner/static/components/faceplate/builders/StationSteps.js, hqptuner/static/css/builder.css, tests/js/components/faceplate-builders/station.test.js, tests/js/components/faceplate-builders/station-steps.test.js
- **Reads:** hqptuner/static/components/faceplate/builders/StationOverview.js#holds, hqptuner/static/components/faceplate/builders/StationSteps.js#nameRow, hqptuner/static/store/faceplate/builders/station-data.js#STATION_COPY, .claude/skills/copy-rules/SKILL.md, docs/spec/design-system.md
- **Decisions:** D-37, D-41
- **Pins:** tests/js/components/faceplate-builders/station.test.js, tests/js/components/faceplate-builders/station-steps.test.js
- **Action:** Tests first, run red. Behavior: the HQPTuner Tips line (`nameTips`, its bold run kept) sits beside the Matrix profiles hold on the Overview and leaves the Name step. The Overview still fits whole at every plate format, the restart line showing included, under the same terms as Task 1: no fit exemption, no skip-list entry, no shortened copy.
- **Verify:** the two touched test files print `exit=0` through `scripts/gate.sh node --import ./tests/js/support/vendor-resolve.js --test <file>`, and the new tests fail on Task 1's tree. Task 1's fit command prints `exit=0`. `scripts/gate.sh make check` prints `exit=0`. The report gives the Overview's measured slack at Compact with and without the restart line. Testing scope: the Tips beside Matrix profiles and absent from Name; fit is the e2e's; stop there.

### Task 3: "We'll start by..." opens the Name step and the Combo paragraph sits on Backend

- **Files:** hqptuner/static/store/faceplate/builders/station-data.js, hqptuner/static/components/faceplate/builders/StationSteps.js, hqptuner/static/css/builder.css, tests/js/components/faceplate-builders/station-steps.test.js, tests/js/components/faceplate-builders/station-backend.test.js
- **Reads:** hqptuner/static/components/faceplate/builders/StationSteps.js#nameRow, hqptuner/static/components/faceplate/builders/StationSteps.js#backendRow, .claude/skills/copy-rules/SKILL.md
- **Decisions:** D-37, D-41
- **Pins:** tests/js/components/faceplate-builders/station-steps.test.js, tests/js/components/faceplate-builders/station-backend.test.js
- **Action:** Tests first, run red. Behavior: the wizard's "We'll start by defining your stations..." paragraph shows on the Name step and the Combo paragraph (`While you can set up any number of endpoints/stations in this wizard, ...`, as D-37 quotes it, its italic `at once` kept) shows on the Backend step; the Name step carries neither the Tips line (moved in Task 2) nor the device line (moved in Plan 13). Both pages still fit.
- **Verify:** the two touched test files print `exit=0` through `scripts/gate.sh node --import ./tests/js/support/vendor-resolve.js --test <file>`, and the new tests fail on Task 2's tree. Task 1's fit command prints `exit=0`. `scripts/gate.sh make check` prints `exit=0`. Testing scope: each paragraph on its page and on no other; stop there.

### Task 4: The Device step carries the owner's two paragraphs

- **Files:** hqptuner/static/store/faceplate/builders/station-data.js, hqptuner/static/components/faceplate/builders/StationDevice.js, tests/js/components/faceplate-builders/station-device.test.js
- **Reads:** hqptuner/static/store/faceplate/builders/station-data.js#STATION_COPY, hqptuner/static/components/faceplate/builders/StationDevice.js#DeviceStep, .claude/skills/copy-rules/SKILL.md
- **Decisions:** D-38, D-41
- **Action:** The two D-38 paragraphs replace `deviceMore`'s two, verbatim, each its own paragraph, beside the well. Nothing else on the page changes.
- **Verify:** `grep -c "power the other(s) down and click Refresh devices so that only the one you want is left" hqptuner/static/store/faceplate/builders/station-data.js` prints `1`, `grep -c "but you see multiple listings, select both and we'll disambiguate them in a minute. This is common for setups with a separate DDC or streamer which connects to the DAC over USB." hqptuner/static/store/faceplate/builders/station-data.js` prints `1`, and `grep -c "two Holo Reds on the same network" hqptuner/static/store/faceplate/builders/station-data.js` prints `0` (they print `0`, `0` and `1` before; today's second paragraph reads "but multiple listings, select both", without "you see" and without the DDC sentence). `scripts/gate.sh node --import ./tests/js/support/vendor-resolve.js --test tests/js/components/faceplate-builders/station-device.test.js` prints `exit=0`. Task 1's fit command prints `exit=0`. Testing scope: copy is data; no new test asserts it.

### Task 5: The Connection answers are each a label over a line, in the owner's words

- **Files:** hqptuner/static/store/faceplate/builders/station-data.js, hqptuner/static/components/faceplate/builders/StationSteps.js, hqptuner/static/store/faceplate/builders/station.js, hqptuner/static/css/builder.css, tests/js/components/faceplate-builders/station-connection.test.js, tests/js/store/faceplate-builders/station.test.js, .filepawl.toml
- **Reads:** hqptuner/static/components/faceplate/builders/StationSteps.js#connectionRow, hqptuner/static/store/faceplate/builders/station.js#ANSWER, .claude/skills/copy-rules/SKILL.md
- **Decisions:** D-39, D-28, D-41
- **Pins:** tests/js/components/faceplate-builders/station-connection.test.js, tests/js/store/faceplate-builders/station.test.js
- **Action:** Tests first, run red. Behavior: the Connection step's three answers read, label over line, `USB or I2S/IIS` over `Up to 32x PCM or DSD2048, pending device limitations.`, `S/PDIF coaxial` over `Up to 4x PCM or DSD64 via DoP.`, `S/PDIF Toslink` over `Up to 2x PCM`, each exactly as written, drawn the way Plan 13 draws Backend's two-line answers. The rail and the Overview read the answer's label, the first line only. Nothing a pick does changes.
- **Verify:** the two touched test files print `exit=0` through `scripts/gate.sh node --import ./tests/js/support/vendor-resolve.js --test <file>`, and the new tests fail on Task 4's tree. Task 1's fit command prints `exit=0`. `scripts/gate.sh make check` prints `exit=0`. Testing scope: the three label and line pairs, the rail reading the label alone; stop there.

### Task 6: The builder titles read Station Builder, Profile Builder and Snapshot Builder everywhere

- **Files:** hqptuner/static/store/faceplate/builders/station-data.js, hqptuner/static/components/faceplate/Header.js, hqptuner/static/components/faceplate/builders/SnapshotBuilder.js, hqptuner/static/components/faceplate/builders/ProfileOverview.js, hqptuner/static/components/faceplate/builders/ProfileSteps.js, hqptuner/static/components/faceplate/page/MatrixProfile.js, docs/spec/faceplate.md, docs/spec/state.md, docs/spec/api.md
- **Reads:** hqptuner/static/components/faceplate/Header.js, hqptuner/static/components/faceplate/builders/ProfileOverview.js#TITLE, .claude/skills/copy-rules/SKILL.md
- **Decisions:** D-40
- **Action:** Every user-visible "Station builder", "Profile builder" and "Snapshot builder" (page titles, header buttons, the Matrix profile section's button, close labels) and every one in `docs/spec/faceplate.md`, `docs/spec/state.md` and `docs/spec/api.md` reads "Station Builder", "Profile Builder", "Snapshot Builder". Code comments are not a surface and stay as they are. Markdown through `Edit`, soft-wrapped.
- **Verify:** `grep -rn "Station builder\|Profile builder\|Snapshot builder" docs/spec/faceplate.md docs/spec/state.md docs/spec/api.md` prints nothing, and `grep -rn "Station builder\|Profile builder\|Snapshot builder" hqptuner/static --include='*.js' | grep -v "^[^:]*:[0-9]*:\s*\(//\|\*\|/\*\)"` prints nothing (both print hits before). `scripts/gate.sh make check` prints `exit=0`. Testing scope: a wording change with no behavior; no test asserts it.

## Notes

- Each task's tests land with its behavior; this plan carries its own pin edits.
- `make check` and the e2e fit runs pin most of the host's 18 cores for minutes; say so before each runs.
- Recalled: D-36, D-37 (`phases/12/CONTEXT.md`, phase 12).
