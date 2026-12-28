---
phase: 12
plan: 5
depends_on: [4]
requirements:
  - STAT-01
files:
  - hqptuner/core/checks/limitchecks.py
  - tests/core/test_connection_check.py
  - tests/core/test_dsd48_check.py
  - hqptuner/api/routes/stations.py
  - tests/api/errors/test_station_check_routes.py
  - docs/spec/openapi.json
  - docs/spec/api.md
  - hqptuner/engine/devicecaps.py
  - tests/engine/test_devicecaps.py
  - hqptuner/core/checks/checkbracket.py
  - tests/core/test_check_bracket.py
---

# Phase 12: Station builder - Plan 5: The device limit checks

## Goal

A user can build a station from scratch in the Station builder, change one, and delete one, as `docs/spec/faceplate.md` "Station builder" describes it. This plan gives the builder its last two checks, Connection and the 48k-family DSD check, which read the limits hqplayerd logs when it connects to the station's device.

## Must be true when done

- The Connection check, for a USB or I2S station, answers the PCM and DSD rates the station's device announces when hqplayerd connects to it, or says the device announced nothing.
- The 48k-family DSD check answers yes or no for the station's device, or says it announced nothing.
- After either check the running config reads the backend and device it had before, confirmed by readback.
- Both run on tap with something playing and with nothing playing, and neither is refused.

## Context

- Locked: D-14 (the limits come from the log hqplayerd writes on connecting to the device, the only source), D-11 (restore and readback), D-12 (new operations), D-01 (never refused or held).
- The check brings about a connect to a device that is not the loaded one by restoring the running config with the station's backend and device written in, inside Plan 4's restore bracket, and reads the announcement after the restart. The daemon announces the device it opened, with one line per format, on every endpoint connect (`hqptuner/engine/devicecaps.py` docstring), and opens the selected device on that restore; the Output drawer's rate menus already read the announcement this way after a device change (`hqptuner/core/engineread.py` `refresh_device_caps`).
- Absence of evidence narrows nothing (`hqptuner/engine/devicecaps.py` docstring): no announcement, or one naming another device, is the "announced nothing" answer, never a guess.
- The 48k-family test is standard arithmetic on the announced rates (a DSD rate that is a whole multiple of 48 kHz times 64), not a probe of HQPlayer's design.
- Out of scope: the builder's UI; any measurement of filter design; any `CHANGELOG.md` entry.
- Footprint: no task touches the production daemon; `make check` pins most of the 18 cores for a few minutes. Say so before each run.

## Tasks

### Task 1: The Connection check reads the station device's announced limits

- **Files:** hqptuner/core/checks/limitchecks.py, tests/core/test_connection_check.py
- **Reads:** hqptuner/core/checks/checkbracket.py, hqptuner/engine/devicecaps.py#DeviceCaps, hqptuner/engine/devicecaps.py#caps_for, hqptuner/core/engineread.py#refresh_device_caps, hqptuner/fields/query.py#device_field, tests/support/fake_http.py, docs/spec/wizard/wizard.md
- **Decisions:** D-14, D-11, D-12, D-01
- **Action:** Tests first, against `tests/support/fake_http.py` with a `/log` table carrying an announcement, run red. Behavior: given the station's backend and device, the check runs Plan 4's restore bracket with that backend and device as the probe config; its observation is a forced log read (no held text) and `devicecaps.caps_for` for that device. It answers the announced PCM and DSD rates, or "announced nothing" when the log holds no announcement for that device; the bracket's readback shows backend and device back to their before-values. A single read after ready, no polling on a clock (`docs/spec/testing.md` rule 7). Coax and Toslink answers never call it: their limits are fixed by the answer (the builder's, Plan 7).
- **Verify:** `scripts/gate.sh .venv/bin/pytest -m "not live" -q tests/core/test_connection_check.py` prints `exit=0`, and the file fails at the base. Testing scope: the announced rates answered, "announced nothing" for a log without that device's block and for one naming another device, the fake's backend and device back after; stop there.

### Task 2: The 48k-family DSD check answers yes or no

- **Files:** hqptuner/core/checks/limitchecks.py, tests/core/test_dsd48_check.py
- **Reads:** hqptuner/core/checks/limitchecks.py, hqptuner/engine/devicecaps.py#DeviceCaps, docs/spec/wizard/wizard.md
- **Decisions:** D-14, D-11, D-12
- **Action:** Tests first, run red. Plan the split first: a pure function takes announced DSD rates and returns whether any is 48k-family (a whole multiple of 48000 times 64). The check runs the same bracket and log read as Task 1 for the station's device and answers yes, no, or "announced nothing". Share Task 1's bracket and read rather than copying them (jscpd gates at 2.3%).
- **Verify:** `scripts/gate.sh .venv/bin/pytest -m "not live" -q tests/core/test_dsd48_check.py` prints `exit=0`, and the new tests fail against Task 1's tree. Testing scope: the pure function on a 44.1k-only list, a list with a 48k-family rate and an empty list; one check run against the fake answering yes; stop there.

### Task 3: The two limit checks are served

- **Files:** hqptuner/api/routes/stations.py, tests/api/errors/test_station_check_routes.py, docs/spec/openapi.json, docs/spec/api.md
- **Reads:** hqptuner/api/routes/stations.py, tests/api/errors/test_station_check_routes.py, docs/spec/api.md
- **Decisions:** D-01, D-12, D-14
- **Action:** Tests first, run red. Behavior: the Connection and 48k-family DSD checks each have a `POST` route beside Plan 4's three, in the same shape: the typed answer with the bracket's readback, the config routes' refusal for a failed daemon call, no 409 and no wait whether State reports playing or stopped. Accept the OpenAPI snapshot with `--write`; extend Plan 4's checks paragraph in `docs/spec/api.md` with the two routes, their cost (two restarts each) and that they read the device's own announcement.
- **Verify:** `scripts/gate.sh .venv/bin/pytest -m "not live" -q tests/api/errors/test_station_check_routes.py` prints `exit=0`, and the new tests fail against Task 2's tree; `scripts/gate.sh .venv/bin/python scripts/gates/check_openapi.py` prints `exit=0`; `scripts/gate.sh make check` prints `exit=0`. Testing scope: each route's answer with State playing and stopped, and a daemon failure's code; stop there.
