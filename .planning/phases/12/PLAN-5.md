---
phase: 12
plan: 5
depends_on: [4]
requirements:
  - STAT-01
files:
  - scripts/probes/probe_device_announce.py
  - hqptuner/core/limitchecks.py
  - tests/core/test_connection_check.py
  - tests/core/test_dsd48_check.py
  - hqptuner/api/routes/stations.py
  - tests/api/test_station_check_routes.py
  - docs/spec/openapi.json
  - docs/spec/api.md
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
- How the check brings about a connect to a device that is not the loaded one is the planner's call (flagged Unclear): it restores the running config with the station's backend and device written in, inside Plan 4's restore bracket, and reads the announcement after the restart. Whether a restart alone writes the announcement, or only playback does, is unsettled (400 log lines on 2026-11-27 held none), so Task 1 settles it where the answer lives, on the production daemon, before any check is built on it.
- Absence of evidence narrows nothing (`hqptuner/engine/devicecaps.py` docstring): no announcement, or one naming another device, is the "announced nothing" answer, never a guess.
- The 48k-family test is standard arithmetic on the announced rates (a DSD rate that is a whole multiple of 48 kHz times 64), not a probe of HQPlayer's design.
- Out of scope: the builder's UI; any measurement of filter design; any `CHANGELOG.md` entry.
- Footprint: Task 1 restarts hqplayerd once (about 6 s of outage) and only when the engine is idle; `make check` pins most of the 18 cores for a few minutes. Say so before each run.

## Tasks

### Task 1: An idle-gated probe settles whether a restart writes the device announcement

- **Files:** scripts/probes/probe_device_announce.py
- **Reads:** scripts/probes/capture_pcm_enums.py, .claude/skills/live-daemon/SKILL.md, hqptuner/engine/devicecaps.py#parse_caps, hqptuner/engine/devicecaps.py#caps_for, hqptuner/conf/httpconf.py#HttpConfigClient, hqptuner/engine/control.py#ControlClient
- **Decisions:** D-14
- **Action:** Load the `live-daemon` skill first. Write a probe in the `capture_pcm_enums.py` pattern, through the repo's tested lanes only (`HttpConfigClient`, `ControlClient`, never curl): abort before any write unless `State` reads `state="0"`; record the running config's backend and device and the log's last device announcement; restore the daemon onto its own running config unchanged (one restart, nothing changed), await it, read the log afresh and print whether a new announcement for the selected device appeared after the restart, with its format lines; then confirm by `State` readback and by the file config that backend and device read as before. Credentials from `hqpcreds` (`set -a; source hqpcreds; set +a`). Run it once.
- **Verify:** the probe's output states, from the daemon itself, either "announcement after restart: yes" with the device and its formats, or "no". On yes, Tasks 2 and 3 proceed as written. On no, stop the plan before Task 2 and raise a 6.1 question to the owner quoting the probe's output: the Connection and 48k-family checks then have nothing a restart can make the daemon write, and how to bring about a connect is the owner's decision. The probe's own readback line shows backend and device unchanged. `scripts/gate.sh .venv/bin/mypy scripts/probes/probe_device_announce.py` prints `exit=0`. Testing scope: one live run, no committed test (a probe, not product code).

### Task 2: The Connection check reads the station device's announced limits

- **Files:** hqptuner/core/limitchecks.py, tests/core/test_connection_check.py
- **Reads:** hqptuner/core/checkbracket.py, hqptuner/engine/devicecaps.py#DeviceCaps, hqptuner/engine/devicecaps.py#caps_for, hqptuner/core/engineread.py#refresh_device_caps, hqptuner/fields/query.py#device_field, tests/support/fake_http.py, docs/spec/wizard/wizard.md
- **Decisions:** D-14, D-11, D-12, D-01
- **Action:** Tests first, against `tests/support/fake_http.py` with a `/log` table carrying an announcement, run red. Behavior: given the station's backend and device, the check runs Plan 4's restore bracket with that backend and device as the probe config; its observation is a forced log read (no held text) and `devicecaps.caps_for` for that device. It answers the announced PCM and DSD rates, or "announced nothing" when the log holds no announcement for that device; the bracket's readback shows backend and device back to their before-values. A single read after ready, no polling on a clock (`docs/spec/testing.md` rule 7). Coax and Toslink answers never call it: their limits are fixed by the answer (the builder's, Plan 7).
- **Verify:** `scripts/gate.sh .venv/bin/pytest -m "not live" -q tests/core/test_connection_check.py` prints `exit=0`, and the file fails at the base. Testing scope: the announced rates answered, "announced nothing" for a log without that device's block and for one naming another device, the fake's backend and device back after; stop there.

### Task 3: The 48k-family DSD check answers yes or no

- **Files:** hqptuner/core/limitchecks.py, tests/core/test_dsd48_check.py
- **Reads:** hqptuner/core/limitchecks.py, hqptuner/engine/devicecaps.py#DeviceCaps, docs/spec/wizard/wizard.md
- **Decisions:** D-14, D-11, D-12
- **Action:** Tests first, run red. Plan the split first: a pure function takes announced DSD rates and returns whether any is 48k-family (a whole multiple of 48000 times 64). The check runs the same bracket and log read as Task 2 for the station's device and answers yes, no, or "announced nothing". Share Task 2's bracket and read rather than copying them (jscpd gates at 2.3%).
- **Verify:** `scripts/gate.sh .venv/bin/pytest -m "not live" -q tests/core/test_dsd48_check.py` prints `exit=0`, and the new tests fail against Task 2's tree. Testing scope: the pure function on a 44.1k-only list, a list with a 48k-family rate and an empty list; one check run against the fake answering yes; stop there.

### Task 4: The two limit checks are served

- **Files:** hqptuner/api/routes/stations.py, tests/api/test_station_check_routes.py, docs/spec/openapi.json, docs/spec/api.md
- **Reads:** hqptuner/api/routes/stations.py, tests/api/test_station_check_routes.py, docs/spec/api.md
- **Decisions:** D-01, D-12, D-14
- **Action:** Tests first, run red. Behavior: the Connection and 48k-family DSD checks each have a `POST` route beside Plan 4's three, in the same shape: the typed answer with the bracket's readback, the config routes' refusal for a failed daemon call, no 409 and no wait whether State reports playing or stopped. Accept the OpenAPI snapshot with `--write`; extend Plan 4's checks paragraph in `docs/spec/api.md` with the two routes, their cost (two restarts each) and that they read the device's own announcement.
- **Verify:** `scripts/gate.sh .venv/bin/pytest -m "not live" -q tests/api/test_station_check_routes.py` prints `exit=0`, and the new tests fail against Task 3's tree; `scripts/gate.sh .venv/bin/python scripts/gates/check_openapi.py` prints `exit=0`; `scripts/gate.sh make check` prints `exit=0`. Testing scope: each route's answer with State playing and stopped, and a daemon failure's code; stop there.
