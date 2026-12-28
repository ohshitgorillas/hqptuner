---
phase: 12
plan: 12
depends_on: [9, 11]
requirements:
  - STAT-01
files:
  - hqptuner/static/model/builders/station.js
  - tests/js/model/builders/station.test.js
  - hqptuner/static/store/faceplate/builders/station.js
  - hqptuner/static/store/faceplate/builders/station-checks.js
  - hqptuner/static/store/faceplate/builders/station-data.js
  - hqptuner/static/lib/api.js
  - hqptuner/static/components/faceplate/builders/StationRates.js
  - hqptuner/static/components/faceplate/builders/StationSteps.js
  - hqptuner/static/components/faceplate/builders/StationChecks.js
  - hqptuner/static/css/builder.css
  - tests/js/store/faceplate-builders/station.test.js
  - tests/js/store/faceplate-builders/station-checks.test.js
  - tests/js/components/faceplate-builders/station.test.js
  - tests/js/components/faceplate-builders/station-rates.test.js
  - tests/js/components/faceplate-builders/station-steps.test.js
  - tests/js/components/faceplate-builders/station-connection.test.js
  - tests/js/support/rendered/stationwire.js
  - hqptuner/api/routes/stations.py
  - hqptuner/core/checks/limitchecks.py
  - tests/core/test_dsd48_check.py
  - tests/api/errors/test_station_check_routes.py
  - docs/spec/api.md
  - docs/spec/openapi.json
  - hqptuner/static/components/faceplate/drawers/output/RateDial.js
  - hqptuner/static/store/faceplate/drawers/output.js
  - tests/js/components/faceplate-drawers-output/drawers-output-dial-source.test.js
  - .filepawl.toml
---

# Phase 12: Station builder - Plan 12: DSD on Connection, then Output mode, then one rate

## Goal

A user can build a station from scratch in the Station builder, change one, and delete one, as `docs/spec/faceplate.md` "Station builder" describes it. This plan puts the owner's order into the middle of the walk: Connection settles whether the DAC takes DSD, Output mode asks PCM, SDM or Auto, and Rates asks the one rate that mode needs, with the 48 kHz DSD answer read from rates already known and no check of its own.

## Must be true when done

- The Connection step carries the DoP and any-DSD settings; the Rates step no longer does.
- The 48 kHz DSD answer shows as soon as the station device's DSD rates are known (the held announcement naming it, or the Connection check's answer), with no button and no request for it; `POST /api/station/checks/dsd48` is gone.
- The Output mode step offers PCM, SDM and Auto, writes the station's output mode, and reads it in the rail and on the Overview.
- Rates asks one rate on a PCM or SDM station, the rate of that mode, and both on an Auto station; the rail reads what it asked.

## Context

- Locked: D-10 (Connection settles DSD: coax DSD64 via DoP, Toslink no DSD, USB or I2S what the device announced; the DoP and any-DSD settings move from Rates to Connection; Output mode follows, then Rates with one rate, both on Auto), D-09 (48 kHz DSD from known rates; the route, `api.checkDsd48` and the `dsd48` check entry go), D-11 (Auto in the builder's step), D-28 (every step reads in the rail), D-29 (a pick is not a check), D-32 (each step borrows the owning drawer's control; the DSD rows keep their paragraphs), D-26 (Connection lit from the held announcement, copy clean).
- Flagged, likely: a station whose device announced nothing, ALSA included, reads the 48 kHz DSD answer as not announced.
- Allowances: `store/faceplate/builders/station.js` (405) and `store/faceplate/drawers/output.js` (434) sit at their filepawl allowances; neither grows past it without the owner's ruling (a blocking question, never a split). `station-steps.test.js` is near its 800-line test cap; new Connection tests go in `station-connection.test.js`.
- Out of scope: `docs/spec/wizard/wizard.md`; the faceplate spec (Plan 15 rewrites it whole); the mock viewer's `#dsd48-no` hash (D-22).

## Tasks

### Task 1: The Rates step shows the 48 kHz DSD answer read from the DSD rates already known, with no button

- **Files:** hqptuner/static/model/builders/station.js, hqptuner/static/components/faceplate/builders/StationRates.js, hqptuner/static/components/faceplate/builders/StationChecks.js, hqptuner/static/store/faceplate/builders/station-checks.js, hqptuner/static/store/faceplate/builders/station.js, hqptuner/static/lib/api.js, tests/js/model/builders/station.test.js, tests/js/components/faceplate-builders/station-rates.test.js, tests/js/components/faceplate-builders/station.test.js, tests/js/store/faceplate-builders/station-checks.test.js, .filepawl.toml
- **Reads:** hqptuner/static/components/faceplate/builders/StationRates.js#runDsd48, hqptuner/static/components/faceplate/builders/StationRates.js#Block, hqptuner/static/store/faceplate/builders/station-checks.js#CHECKS, hqptuner/static/store/faceplate/builders/station.js#heldLimits, hqptuner/core/checks/limitchecks.py#dsd48_verdict
- **Decisions:** D-09, D-29, D-26
- **Pins:** tests/js/components/faceplate-builders/station-rates.test.js, tests/js/store/faceplate-builders/station-checks.test.js, tests/js/components/faceplate-builders/station.test.js
- **Action:** Tests first, run red. Behavior: the 48 kHz DSD answer is yes when a DSD rate the station's device announced is a whole multiple of 48 kHz times 64, no when it announced DSD rates and none is, and `not announced` when its Connection check answered that it announced nothing. Its source is whichever is known: the Connection check's answer, else the held announcement when it names the station's device. The Rates step's block of what the hardware supports shows as soon as one is known, its 48kHz DSD line reading the answer. The Check 48kHz DSD button, the `dsd48` check entry, its JSDoc kind and `api.checkDsd48` go in this task, because the button's removal leaves the entry and the client call with no caller and knip and vulture refuse them; nothing sends a request for the answer. The any-DSD write the button's verdict made (`runDsd48`) goes with it; Task 2 brings that write back on the user's own actions.
- **Verify:** the touched JS test files print `exit=0` through `scripts/gate.sh node --import ./tests/js/support/vendor-resolve.js --test <file>`, and the new tests fail on the tree before this task. `grep -rn "checkDsd48\|dsd48" hqptuner/static` prints nothing (it prints hits before). `scripts/gate.sh make check` prints `exit=0`. Testing scope: yes, no and not announced from each source, the block showing once one is known, no request sent; stop there.

### Task 2: The copy's any-DSD setting follows the 48 kHz DSD answer the user's own action brings

- **Files:** hqptuner/static/components/faceplate/builders/StationSteps.js, hqptuner/static/store/faceplate/builders/station.js, hqptuner/static/model/builders/station.js, tests/js/components/faceplate-builders/station-connection.test.js, tests/js/model/builders/station.test.js, tests/js/store/faceplate-builders/station.test.js, .filepawl.toml
- **Reads:** hqptuner/static/components/faceplate/builders/StationSteps.js#pickConnection, hqptuner/static/components/faceplate/builders/StationSteps.js#connectionRow, hqptuner/static/store/faceplate/builders/station.js#pick, hqptuner/static/store/faceplate/builders/station.js#heldLimits
- **Decisions:** D-09, D-26, D-29
- **Pins:** tests/js/components/faceplate-builders/station-connection.test.js, tests/js/store/faceplate-builders/station.test.js
- **Action:** Tests first, run red. Behavior: when the 48 kHz DSD answer arrives from the user's own action, the Connection check's answer or picking USB or I2S while the held announcement names the station's device, the copy's any-DSD setting follows it as the old verdict wrote it: no takes the 48k family out, yes puts it in, not announced writes nothing. Both actions sit in `StationSteps.js` today (`pickConnection` and the Connection check's run), so the write may land there or in a store function they call; either is inside this task's lease. A station opening with the held announcement (the store's `pick`) writes nothing, so its copy opens clean. A pick still sends the daemon nothing. The new tests go in `station-connection.test.js`, created here, because `station-steps.test.js` sits at its 800-line cap; Task 4 moves the existing Connection tests in beside them. `store/faceplate/builders/station.js` stays within its allowance.
- **Verify:** the touched test files print `exit=0` through `scripts/gate.sh node --import ./tests/js/support/vendor-resolve.js --test <file>`, and the new tests fail on Task 1's tree. `scripts/gate.sh make check` prints `exit=0`. Testing scope: any-DSD written for yes and for no after the Connection check and after a USB pick with the held announcement, nothing written for not announced, nothing written on opening, nothing sent; stop there.

### Task 3: The 48k-family DSD route is no longer served

- **Files:** hqptuner/api/routes/stations.py, hqptuner/core/checks/limitchecks.py, tests/core/test_dsd48_check.py, tests/api/errors/test_station_check_routes.py, docs/spec/api.md, docs/spec/openapi.json
- **Reads:** hqptuner/api/routes/stations.py#check_dsd48, hqptuner/core/checks/limitchecks.py#dsd48, scripts/gates/check_openapi.py, docs/spec/api.md
- **Decisions:** D-09
- **Pins:** tests/core/test_dsd48_check.py, tests/api/errors/test_station_check_routes.py
- **Action:** The route `POST /api/station/checks/dsd48`, `limitchecks.dsd48`, `dsd48_verdict` and `Dsd48` go, with the tests that pin only them (`tests/core/test_dsd48_check.py` is deleted; the dsd48 cases in the route refusal test go). The Connection check is untouched. `docs/spec/api.md` lists four check routes, not five, and drops the dsd48 item; `docs/spec/openapi.json` is regenerated the way `scripts/gates/check_openapi.py` expects, never hand-edited. The module docstrings that name the dsd48 check stop naming it.
- **Verify:** `scripts/gate.sh .venv/bin/pytest -m "not live" --no-cov -q tests/api/errors/test_station_check_routes.py tests/core` prints `exit=0`. A test client `POST /api/station/checks/dsd48` answers 404 or 405 (it answers 200 before). `grep -c "dsd48" docs/spec/api.md docs/spec/openapi.json` prints `0` for each. `scripts/gate.sh make check` prints `exit=0` (vulture and the openapi gate included). Testing scope: removal; the remaining check routes are already covered; stop there.

### Task 4: Connection settles whether the DAC takes DSD and carries the DoP and any-DSD settings

- **Files:** hqptuner/static/components/faceplate/builders/StationSteps.js, hqptuner/static/components/faceplate/builders/StationRates.js, hqptuner/static/css/builder.css, tests/js/components/faceplate-builders/station-connection.test.js, tests/js/components/faceplate-builders/station-steps.test.js, tests/js/components/faceplate-builders/station-rates.test.js
- **Reads:** hqptuner/static/components/faceplate/builders/StationSteps.js#connectionRow, hqptuner/static/components/faceplate/builders/StationSteps.js#pickConnection, hqptuner/static/components/faceplate/builders/StationRates.js#copySegment, hqptuner/static/model/builders/station.js#limitsOf, docs/spec/design-system.md
- **Decisions:** D-10, D-32, D-29
- **Pins:** tests/js/components/faceplate-builders/station-connection.test.js, tests/js/components/faceplate-builders/station-steps.test.js, tests/js/components/faceplate-builders/station-rates.test.js
- **Action:** Tests first, run red. Behavior: the Connection step carries the station backend's DoP and any-DSD rows, each the drawer's control with the manual's paragraph beside it as on Rates today; the Rates step no longer carries them. Picking coax settles DSD64 via DoP, so it writes DoP on in the copy besides fixing its limits; picking Toslink fixes no DSD as now; USB or I2S takes the DSD the device announced, as now. A pick still sends the daemon nothing. The existing Connection tests move from `station-steps.test.js` into `station-connection.test.js` with the new ones. The Connection page still fits at every plate format.
- **Verify:** the touched test files print `exit=0` through `scripts/gate.sh node --import ./tests/js/support/vendor-resolve.js --test <file>`, and the new tests fail on Task 3's tree. `HQPTUNER_CHROMIUM=/usr/lib64/chromium-browser/headless_shell scripts/gate.sh .venv/bin/pytest -m e2e --no-cov -q tests/e2e/fit/test_views_fit_every_format.py` prints `exit=0`. `scripts/gate.sh make check` prints `exit=0`. Testing scope: the two rows on Connection and gone from Rates, coax writing DoP on; Toslink and USB limits are already covered; stop there.

### Task 5: The Output mode step offers PCM, SDM and Auto

- **Files:** hqptuner/static/components/faceplate/builders/StationRates.js, hqptuner/static/components/faceplate/builders/StationSteps.js, hqptuner/static/store/faceplate/builders/station.js, hqptuner/static/store/faceplate/builders/station-data.js, hqptuner/static/css/builder.css, tests/js/components/faceplate-builders/station-rates.test.js, tests/js/store/faceplate-builders/station.test.js, .filepawl.toml
- **Reads:** hqptuner/static/store/schema/output.js, hqptuner/static/store/schema/options.js#MODES, hqptuner/static/store/schema/options.js#MODE_CONTROL, hqptuner/static/components/faceplate/drawers/output.js#MODE_OPTIONS, hqptuner/static/store/faceplate/builders/station.js#ANSWER, docs/spec/design-system.md
- **Decisions:** D-10, D-11, D-12, D-28, D-32
- **Pins:** tests/js/components/faceplate-builders/station-rates.test.js, tests/js/store/faceplate-builders/station.test.js
- **Action:** Tests first, run red. Behavior: the Output mode step borrows the Output drawer's Output mode control and paragraph, offering PCM, SDM (DSD) and Auto with the labels the drawer carries (the drawer offers Auto once Plan 9 Task 1 has dropped `MODE_OPTIONS`'s filter, which is why this plan names Plan 9 in `depends_on`; the labels are `MODE_CONTROL`'s in `store/schema/options.js`); picking one writes the copy's output mode as the daemon's form names it and sends the daemon nothing; the step opens lit with the mode the station holds. The rail and the Overview read the mode's label; empty while the copy holds none. The step's guide line stays the DRAFT proposal Plan 11 wrote. `station.js` (store) stays within its allowance.
- **Verify:** the two touched test files print `exit=0` through `scripts/gate.sh node --import ./tests/js/support/vendor-resolve.js --test <file>`, and the new tests fail on Task 4's tree. Task 4's fit command prints `exit=0`. `scripts/gate.sh make check` prints `exit=0`. Testing scope: three options, a pick writing the copy's mode with nothing sent, lit on opening, the rail reading; stop there.

### Task 6: Rates asks the rate of the station's output mode, both on Auto

- **Files:** hqptuner/static/components/faceplate/builders/StationRates.js, hqptuner/static/components/faceplate/drawers/output/RateDial.js, hqptuner/static/store/faceplate/drawers/output.js, hqptuner/static/store/faceplate/builders/station.js, hqptuner/static/css/builder.css, tests/js/components/faceplate-builders/station-rates.test.js, tests/js/components/faceplate-drawers-output/drawers-output-dial-source.test.js, tests/js/store/faceplate-builders/station.test.js, .filepawl.toml
- **Reads:** hqptuner/static/components/faceplate/drawers/output/RateDial.js#RateDial, hqptuner/static/store/faceplate/drawers/output.js#dialView, hqptuner/static/components/faceplate/builders/StationRates.js#dialSource, docs/spec/design-system.md
- **Decisions:** D-10, D-28, D-32
- **Pins:** tests/js/components/faceplate-builders/station-rates.test.js, tests/js/components/faceplate-drawers-output/drawers-output-dial-source.test.js, tests/js/store/faceplate-builders/station.test.js
- **Action:** Tests first, run red. Behavior: on a station whose output mode is PCM, the Rates step's rate dial (still the drawer's, at its full-row size) takes input on the PCM band only; on SDM, the SDM band only; on Auto, both, as today. The rail and the Overview read the rate asked: the PCM tier on PCM, the DSD tier on SDM, both joined as now on Auto. The Output drawer's own dial is unchanged. `store/faceplate/drawers/output.js` and `store/faceplate/builders/station.js` stay within their allowances; the means of limiting the bands is the executor's, but a change to the drawer store that would grow it past 434 lines stops for the owner.
- **Verify:** the touched test files print `exit=0` through `scripts/gate.sh node --import ./tests/js/support/vendor-resolve.js --test <file>`, and the new tests fail on Task 5's tree. Task 4's fit command prints `exit=0`. `scripts/gate.sh make check` prints `exit=0`. Testing scope: PCM station setting only PCM, SDM only SDM, Auto both, the rail reading for each; the drawer's own dial is already covered; stop there.

## Notes

- Task 1 lands before Task 3 so the client stops calling the dsd48 route before the server drops it.
- Task 1's removal of the button also removes the any-DSD write its verdict made; Task 2 restores that write on the user's own actions, so between the two commits the copy's any-DSD setting is written by nothing.
- Each task's tests land with its behavior; this plan carries its own pin edits.
- Open for the owner, not built: whether the Output mode step should steer away from SDM and Auto when Connection settled that the DAC takes no DSD. No decision says so.
- `make check` and the e2e fit runs pin most of the host's 18 cores for minutes; say so before each runs.
- Recalled: D-10 and D-09 (`phases/12/CONTEXT.md`, phase 12).
