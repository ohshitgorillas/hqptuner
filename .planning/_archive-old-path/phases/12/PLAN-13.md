---
phase: 12
plan: 13
depends_on: [10, 12]
requirements:
  - STAT-01
files:
  - hqptuner/static/store/faceplate/builders/station.js
  - hqptuner/static/store/faceplate/builders/station-checks.js
  - hqptuner/static/store/faceplate/builders/station-data.js
  - hqptuner/static/components/faceplate/builders/StationSteps.js
  - hqptuner/static/components/faceplate/builders/StationDevice.js
  - hqptuner/static/css/builder.css
  - tests/js/store/faceplate-builders/station.test.js
  - tests/js/store/faceplate-builders/station-checks.test.js
  - tests/js/components/faceplate-builders/station-backend.test.js
  - tests/js/components/faceplate-builders/station-steps.test.js
  - tests/js/components/faceplate-builders/station-device.test.js
  - tests/js/support/rendered/builderwire.js
  - .filepawl.toml
---

# Phase 12: Station builder - Plan 13: The Backend step writes the daemon's own local backend, and the NAA page has a way back

## Goal

A user can build a station from scratch in the Station builder, change one, and delete one, as `docs/spec/faceplate.md` "Station builder" describes it. This plan makes the Backend step's direct answer write whichever local backend the running daemon offers (ALSA, CoreAudio, or WASAPI or ASIO with a question between them), and makes the NAA bring-up a page the user can leave the way they came.

## Must be true when done

- The Backend step shows two answers, each a one-line label over a second line, `ALSA, CoreAudio, WASAPI/ASIO` under the direct answer and `Network Audio Adapter (NAA)` under the network one, without HQPlayer's doc sentence.
- On a daemon whose form lists CoreAudio, the direct answer writes CoreAudio, the Device step lists CoreAudio devices, and Save sends the CoreAudio backend and the device picked.
- On a daemon whose form lists both WASAPI and ASIO, the direct answer asks which, with I don't know choosing WASAPI under the owner's line; on one listing only ALSA it asks nothing.
- The Backend step carries the "If the device isn't plugged in..." line, its last word and period never wrapping alone, and its link opens the NAA bring-up; the bring-up offers a way back to the page it was opened from.

## Context

- Locked: D-33 (Backend's two answers; the direct answer writes the local backend the daemon's form lists), D-34 (CoreAudio with its device; Plan 10 built the server side and the drawer), D-35 (WASAPI or ASIO, I don't know chooses WASAPI, the owner's line `Selecting 'I don't know' chooses WASAPI, which works with everything. Only certain devices support ASIO.` verbatim), D-32 (no doc sentence on Backend), D-30 (the NAA page keeps where it was opened from and offers a way back; Backend links to it), D-37 (the device line moves from Name to Backend; its final period does not wrap alone), D-41.
- Today the builder knows two backends: `store/faceplate/builders/station.js` `DEVICE_FIELD` (network, alsa) and `backendKey` (`net_` or `alsa_`). `store/ui/backends.js` `fieldOf(backend, setting)` already maps every backend to its fields; Plan 10 adds CoreAudio there.
- Flagged: the WASAPI/ASIO question's own wording was never given; the draft "Which Windows audio driver does your DAC use?" is a proposal, marked DRAFT. Flagged unclear: whether the NAA bring-up should stop taking the Device page's well over; it stays drawn where it is, and the owner is asked at hand-back (Plan 15).
- `store/faceplate/builders/station.js` stays within its 405-line allowance; bring-up state may move to `station-checks.js`, where `bringUpShown` and `toggleBringUp` live. Backend tests move from `station-steps.test.js` to `station-backend.test.js`.

## Tasks

### Task 1: The builder's per-backend settings follow the station's backend, whichever it is

- **Files:** hqptuner/static/store/faceplate/builders/station.js, hqptuner/static/store/faceplate/builders/station-checks.js, tests/js/store/faceplate-builders/station.test.js, tests/js/store/faceplate-builders/station-checks.test.js, tests/js/support/rendered/builderwire.js, .filepawl.toml
- **Reads:** hqptuner/static/store/faceplate/builders/station.js#DEVICE_FIELD, hqptuner/static/store/faceplate/builders/station.js#backendKey, hqptuner/static/store/faceplate/builders/station.js#deviceField, hqptuner/static/store/ui/backends.js#fieldOf, hqptuner/static/store/faceplate/builders/station-checks.js#wellView
- **Decisions:** D-33, D-34
- **Pins:** tests/js/store/faceplate-builders/station.test.js, tests/js/store/faceplate-builders/station-checks.test.js
- **Action:** Tests first, run red. Behavior: every per-backend setting the builder reads or writes (the device, DAC bits, DoP, any-DSD) is the field of the station's own backend, for network, ALSA, CoreAudio, WASAPI and ASIO alike, so a CoreAudio or WASAPI station's Device step lists that backend's devices from the daemon's form and its include box writes that backend's device field, and its Connection, Rates and DAC bits steps read and write that backend's settings. Combo stays a backend with no device field. Use the mapping `store/ui/backends.js` already holds rather than a second one. The network and ALSA behavior already built is unchanged.
- **Verify:** the two touched store test files print `exit=0` through `scripts/gate.sh node --import ./tests/js/support/vendor-resolve.js --test <file>`, and the new tests fail on the tree before this task. `scripts/gate.sh make check` prints `exit=0`. Testing scope: a CoreAudio and a WASAPI station each listing their own devices and writing their own device, DAC bits and DoP fields; network and ALSA are already covered; stop there.

### Task 2: Backend's two answers, and the direct answer writes the daemon's local backend

- **Files:** hqptuner/static/components/faceplate/builders/StationSteps.js, hqptuner/static/store/faceplate/builders/station-data.js, hqptuner/static/store/faceplate/builders/station.js, hqptuner/static/css/builder.css, tests/js/components/faceplate-builders/station-backend.test.js, tests/js/components/faceplate-builders/station-steps.test.js, tests/js/store/faceplate-builders/station.test.js, .filepawl.toml
- **Reads:** hqptuner/static/components/faceplate/builders/StationSteps.js#backendRow, hqptuner/static/components/faceplate/builders/StationSteps.js#choiceLine, hqptuner/static/components/faceplate/drawer/Choice.js, hqptuner/static/store/faceplate/builders/station-data.js#STATION_COPY, .claude/skills/copy-rules/SKILL.md, docs/spec/design-system.md
- **Decisions:** D-33, D-32, D-34, D-41
- **Pins:** tests/js/components/faceplate-builders/station-backend.test.js, tests/js/components/faceplate-builders/station-steps.test.js
- **Action:** Load `copy-rules`. Tests first, run red. Behavior: the Backend step shows two answers, the direct one and the network one, each its label on one line over a second line, `ALSA, CoreAudio, WASAPI/ASIO` and `Network Audio Adapter (NAA)` (owner-approved, verbatim), the way the drawer's `Choice.js` draws a line with its sub-line; each label stays on one line at every plate format. The labels are the wizard's two answers with their trailing `(ALSA)` and `(NAA)` dropped, since the second lines now name them; that drop changes owner copy, so mark both labels `// DRAFT` for Plan 15. HQPlayer's doc sentence (`Specifies the type of output device.`) is not printed. Picking the direct answer writes the one local backend the daemon's form lists (ALSA on Linux, CoreAudio on macOS); a form listing both WASAPI and ASIO is Task 3's; the network answer writes the network backend. The step lights the direct answer for any local backend the station holds. A pick sends the daemon nothing. The Backend tests move from `station-steps.test.js` to `station-backend.test.js`.
- **Verify:** the touched test files print `exit=0` through `scripts/gate.sh node --import ./tests/js/support/vendor-resolve.js --test <file>`, and the new tests fail on Task 1's tree. `HQPTUNER_CHROMIUM=/usr/lib64/chromium-browser/headless_shell scripts/gate.sh .venv/bin/pytest -m e2e --no-cov -q tests/e2e/fit/test_views_fit_every_format.py` prints `exit=0`. `scripts/gate.sh make check` prints `exit=0`. Testing scope: the two answers with their second lines and no doc sentence; on a form listing CoreAudio, the direct answer writing CoreAudio and a Save sending the CoreAudio backend with the device picked (AC5); on ALSA, ALSA; the lit answer for a CoreAudio station; stop there.

### Task 3: A daemon offering WASAPI and ASIO asks which

- **Files:** hqptuner/static/components/faceplate/builders/StationSteps.js, hqptuner/static/store/faceplate/builders/station-data.js, hqptuner/static/store/faceplate/builders/station.js, hqptuner/static/css/builder.css, tests/js/components/faceplate-builders/station-backend.test.js, .filepawl.toml
- **Reads:** hqptuner/static/components/faceplate/builders/StationSteps.js#choiceRow, hqptuner/static/store/faceplate/builders/station-data.js#STATION_COPY, .claude/skills/copy-rules/SKILL.md
- **Decisions:** D-35, D-29, D-41
- **Pins:** tests/js/components/faceplate-builders/station-backend.test.js
- **Action:** Load `copy-rules`. Tests first, run red. Behavior: when the daemon's form lists both WASAPI and ASIO and the direct answer is picked, the Backend step asks which, with the answers WASAPI, ASIO and I don't know (the IPv6 question's approved `I don't know`), and under them the owner's line verbatim: `Selecting 'I don't know' chooses WASAPI, which works with everything. Only certain devices support ASIO.` WASAPI and I don't know write the WASAPI backend; ASIO writes ASIO. The question's own wording is a proposal marked `// DRAFT`. On a form that does not list both, nothing is asked. A station opening on WASAPI or ASIO lights that answer. A pick sends the daemon nothing.
- **Verify:** `scripts/gate.sh node --import ./tests/js/support/vendor-resolve.js --test tests/js/components/faceplate-builders/station-backend.test.js` prints `exit=0`, and the new tests fail on Task 2's tree. Task 2's fit command prints `exit=0`. `scripts/gate.sh make check` prints `exit=0`. Testing scope: the question shown only for a form listing both, I don't know saving WASAPI (AC5), ASIO saving ASIO, the owner's line present; stop there.

### Task 4: The device line moves from Name to Backend, its last word never wrapping alone

- **Files:** hqptuner/static/store/faceplate/builders/station-data.js, hqptuner/static/components/faceplate/builders/StationSteps.js, hqptuner/static/css/builder.css, tests/js/components/faceplate-builders/station-backend.test.js, tests/js/components/faceplate-builders/station-steps.test.js, .filepawl.toml
- **Reads:** hqptuner/static/components/faceplate/builders/StationSteps.js#nameRow, hqptuner/static/components/faceplate/builders/StationSteps.js#backendRow, hqptuner/static/store/faceplate/builders/station.js#openBringUp, docs/spec/design-system.md
- **Decisions:** D-37, D-30
- **Pins:** tests/js/components/faceplate-builders/station-backend.test.js, tests/js/components/faceplate-builders/station-steps.test.js
- **Action:** Tests first, run red. Behavior: the `deviceLine` paragraph (`If the device isn't plugged in...`, with its `here` link) leaves the Name step and sits on the Backend step, and its final word and period never wrap onto a line alone at any plate format. Its `here` opens the NAA bring-up, as it does from Name today; `Network Audio Adapters ›` and an NAA backend listing nothing still open it too. No new word is written.
- **Verify:** the touched test files print `exit=0` through `scripts/gate.sh node --import ./tests/js/support/vendor-resolve.js --test <file>`, and the new tests fail on Task 3's tree. Task 2's fit command prints `exit=0`. `scripts/gate.sh make check` prints `exit=0`. The report names the plate formats at which the Backend page was read by eye for the period's wrap. Testing scope: the line on Backend and gone from Name, its link opening the bring-up; stop there.

### Task 5: The NAA bring-up leads back to the page it was opened from

- **Files:** hqptuner/static/store/faceplate/builders/station.js, hqptuner/static/store/faceplate/builders/station-checks.js, hqptuner/static/components/faceplate/builders/StationDevice.js, hqptuner/static/css/builder.css, tests/js/components/faceplate-builders/station-device.test.js, tests/js/components/faceplate-builders/station-backend.test.js, .filepawl.toml
- **Reads:** hqptuner/static/store/faceplate/builders/station.js#openBringUp, hqptuner/static/store/faceplate/builders/station-checks.js#bringUpShown, hqptuner/static/store/faceplate/builders/station-checks.js#toggleBringUp, hqptuner/static/components/faceplate/builders/StationDevice.js#naa, docs/spec/design-system.md
- **Decisions:** D-30, D-31
- **Pins:** tests/js/components/faceplate-builders/station-device.test.js
- **Action:** Tests first, run red. Behavior: the bring-up keeps the page it was opened from and offers a way back to that page, worded with the builder's existing `Back`; taking it returns to that page with the bring-up shut. Where the bring-up draws stays as it is (the takeover question goes to the owner at hand-back). No new word is written. `store/faceplate/builders/station.js` stays within its allowance; the origin may live in `station-checks.js` beside `bringUpShown`.
- **Verify:** the touched test files print `exit=0` through `scripts/gate.sh node --import ./tests/js/support/vendor-resolve.js --test <file>`, and the new tests fail on Task 4's tree. Task 2's fit command prints `exit=0`. `scripts/gate.sh make check` prints `exit=0`. Testing scope: the way back from the bring-up opened from Backend and from Device, each landing on its own page with the bring-up shut; stop there.

## Notes

- Each task's tests land with its behavior; this plan carries its own pin edits.
- `make check` and the e2e fit runs pin most of the host's 18 cores for minutes; say so before each runs.
- Recalled: D-30 (`phases/12/CONTEXT.md`, phase 12).
