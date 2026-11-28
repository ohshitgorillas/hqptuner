---
phase: 12
plan: 4
depends_on: [1, 3]
requirements:
  - STAT-01
files:
  - hqptuner/core/checks/__init__.py
  - hqptuner/core/checks/checkbracket.py
  - hqptuner/core/checkbracket.py
  - tests/core/test_check_bracket.py
  - hqptuner/core/checks/rescanbracket.py
  - tests/core/test_rescan_bracket.py
  - hqptuner/core/checks/netchecks.py
  - tests/core/test_naa_bringup.py
  - tests/core/test_ipv6_check.py
  - hqptuner/core/checks/usbcheck.py
  - tests/core/test_usb_listings.py
  - hqptuner/api/routes/stations.py
  - tests/api/errors/test_station_check_routes.py
  - docs/spec/openapi.json
  - docs/spec/api.md
---

# Phase 12: Station builder - Plan 4: The network and USB checks

## Goal

A user can build a station from scratch in the Station builder, change one, and delete one, as `docs/spec/faceplate.md` "Station builder" describes it. This plan gives the builder three of its five checks as served backend operations: NAA bring-up (Refresh devices), IPv6 detection and the USB listings check, each running when tapped, restoring what it changed on the running daemon and confirming by readback.

## Must be true when done

- Refresh devices in the builder answers the network listings the daemon offers after a rescan, and puts back the live settings the rescan dropped.
- The IPv6 check answers whether the station's NAA stays listed with IPv6 on, and afterwards the running config reads the IPv6 setting it had before, IPv4 again after a check that fails.
- The USB listings check, given two listings of one device, keeps the one that disappeared after the rescan; both gone or neither gone answers the failure verdict, naming which.
- Each check starts on tap with something playing and with nothing playing, and none is refused.
- Two checks tapped at once run one after the other, and the daemon ends on the config it had before either.

## Context

- Locked: D-01 (checks run when tapped, never refused or held for idle), D-02 (the USB verdict: the listing that went is the station's), D-11 (a check restores and confirms by readback), D-12 (the checks are new operations on the tested HTTP lane), D-13 (IPv6: restart with IPv6 on, keep it only if the NAA stays listed), D-15 (no store of hidden listings), D-16 (no mock hash read by the app).
- A check never writes the station: it changes the running daemon only for as long as it runs, and its verdict is the builder's to write into its own copy (Plans 6 and 7).
- Two shapes of check. A check that needs a different running config (IPv6 here; Connection and 48k-family DSD in Plan 5) runs inside a restore bracket: the realized running config captured first (as `presetlane.save` builds it), the probe config restored, the observation, the captured config restored, readback. A check that only rescans (Refresh devices, USB listings) runs inside a rescan bracket: the rescan stops the engine and drops live-routed settings (`engineread.refresh_devices` docstring), so the live settings are captured before (`lanes/live/snapshot.live_snapshot`) and put back after through `lanes/live/lane.apply_preset`, which is readback-verified. The Output drawer's own rescan is not changed.
- D-01 against the live daemon: HQPTuner's code never idle-gates; only dev and test runs against the production daemon do, and nothing in this plan runs against it.
- Out of scope: the Connection and 48k-family DSD checks (Plan 5), the builder's UI (Plans 6 and 7), any store of hidden listings (D-15), any `CHANGELOG.md` entry.
- Every gate goes through `scripts/gate.sh`; `make check` pins most of the 18 cores for a few minutes.

## Tasks

### Task 1: The restore bracket puts back the running config and confirms it

- **Files:** hqptuner/core/checks/checkbracket.py, tests/core/test_check_bracket.py
- **Reads:** hqptuner/presets/presetlane.py#save, hqptuner/presets/presetlane.py#load, hqptuner/presets/realized.py#realized_config, hqptuner/conf/engineconf.py#base_config_xml, hqptuner/conf/presetconf.py#apply_edits, hqptuner/conf/presetzip.py#restore_zip_with_working, hqptuner/presets/presetops.py#PresetOps, hqptuner/presets/fileconfig.py, hqptuner/lanes/settle.py, hqptuner/core/manager.py, tests/support/fake_http.py, docs/spec/testing.md
- **Decisions:** D-11, D-12, D-01
- **Action:** Tests first, against `tests/support/fake_http.py`, run red. Behavior: given the config fields a check needs changed and the observation it makes, the bracket takes a safety backup (as `PresetOps.persist_backup_for_apply` does), captures the realized running config, restores it with the check's fields written over it (restart), awaits ready, runs the observation, then restores the captured config (restart), awaits ready, re-reads the file config and answers, as one typed result, the observation's answer beside whether every field the check changed reads its before-value again (and which do not). The restore back runs even when the observation raised, and the error then propagates after it. Checks are serialized: a second check started while one runs waits until the first has restored and read back, then captures, so it can never capture the first check's probe config as "before"; it is never refused (D-01). No idle gate.
- **Verify:** `scripts/gate.sh .venv/bin/pytest -m "not live" -q tests/core/test_check_bracket.py` prints `exit=0`, and the file fails at the base (no module). Testing scope: the fake's running config after a bracket equal to before on the changed fields, the observation seeing the probe value, an observation that raises still leaving the config restored, a readback mismatch reported field by field (the fake's restore refusal tables give it), and two brackets started together with `asyncio.gather` over two different probe values ending with the fake on the original config and each observation seeing only its own value; the last case must fail against a bracket without serialization; stop there.

### Task 2: The rescan bracket puts back the live settings a rescan drops

- **Files:** hqptuner/core/checks/rescanbracket.py, tests/core/test_rescan_bracket.py
- **Reads:** hqptuner/core/engineread.py#refresh_devices, hqptuner/lanes/live/snapshot.py#live_snapshot, hqptuner/lanes/live/lane.py#apply_preset, hqptuner/presets/livesnapshots.py#apply, hqptuner/core/checks/checkbracket.py, tests/support/fake_control.py, tests/support/fake_http.py
- **Decisions:** D-11, D-12, D-01
- **Action:** Tests first, against the fake daemons, run red. Behavior: the bracket captures the live settings the engine runs (`live_snapshot`), rescans through `engineread.refresh_devices` (restart, forms refetched), runs the observation on the refreshed forms, then puts the captured live settings back through `lane.apply_preset` and answers, as one typed result, the observation's answer beside the live apply's readback report. When the engine's chain is unknown (`ChainUnknownError`) there is nothing to capture; the rescan still runs and the result says no live settings were put back. It shares Task 1's serialization, so a rescan never runs inside another check's bracket. No idle gate.
- **Verify:** `scripts/gate.sh .venv/bin/pytest -m "not live" -q tests/core/test_rescan_bracket.py` prints `exit=0`, and the file fails at the base. Testing scope: one rescan reaching the fake HTTP daemon, the fake control daemon's State afterwards carrying the captured live values, the unknown-chain case rescanning with nothing put back, a rescan and a restore bracket started together running one after the other; stop there.

### Task 3: NAA bring-up answers the network listings after Refresh devices

- **Files:** hqptuner/core/checks/netchecks.py, tests/core/test_naa_bringup.py
- **Reads:** hqptuner/core/checks/rescanbracket.py, hqptuner/conf/httpforms.py, hqptuner/fields/query.py#device_field, hqptuner/static/store/faceplate/drawers/output.js#deviceView, docs/spec/wizard/wizard.md
- **Decisions:** D-12, D-11, D-16
- **Action:** Tests first, run red. Behavior: the bring-up runs Task 2's rescan bracket and answers the network device listings the refreshed `/config` form offers for `net_device`, in the daemon's order (the engine is the enumeration authority), each as the daemon names it; an empty list is an answer, not an error (the builder opens the bring-up on its own when an NAA backend lists nothing). The grouping by host is the frontend's, as `deviceView` does it today.
- **Verify:** `scripts/gate.sh .venv/bin/pytest -m "not live" -q tests/core/test_naa_bringup.py` prints `exit=0`, and the file fails at the base. Testing scope: the listings the fake's refreshed form offers, an empty list answered as empty; the bracket is Task 2's; stop there.

### Task 4: The IPv6 check keeps IPv6 only if the NAA stays listed

- **Files:** hqptuner/core/checks/netchecks.py, tests/core/test_ipv6_check.py
- **Reads:** hqptuner/core/checks/checkbracket.py, hqptuner/fields/register.py, hqptuner/static/store/schema/options.js#DISCOVERY, docs/spec/wizard/wizard.md, tests/support/fake_config_xml.py
- **Decisions:** D-13, D-11, D-01
- **Action:** Tests first, run red. Behavior: given the station's NAA listing, the check runs Task 1's restore bracket with the network backend and `net_ipv6` on as the probe config; its observation is whether that listing is among the `net_device` listings the restarted daemon offers. It answers kept (the listing stayed: the builder writes IPv6 on) or not kept (the builder keeps IPv4), and in both cases the running config reads its before-value of `net_ipv6` and `backend` afterwards, confirmed by the bracket's readback. Read the `net_ipv6` values from the register and the Discovery options, never a literal guessed here. Before writing, look up IPv6 discovery with the hqpdoc tools (`hqp_find` "IPv6"); the readme gives only "Enable/disable IPv6 support", so the check restarts as the wizard says rather than rescanning (flagged assumption).
- **Verify:** `scripts/gate.sh .venv/bin/pytest -m "not live" -q tests/core/test_ipv6_check.py` prints `exit=0`, and the file fails against Task 3's tree. Testing scope: kept when the fake lists the NAA under IPv6, not kept when it does not, the fake's `net_ipv6` reading IPv4 again after a failed check that started on IPv4; stop there.

### Task 5: The USB listings check keeps the listing that went

- **Files:** hqptuner/core/checks/usbcheck.py, tests/core/test_usb_listings.py
- **Reads:** hqptuner/core/checks/rescanbracket.py, hqptuner/fields/query.py#device_field, docs/spec/wizard/wizard.md, docs/spec/faceplate.md, docs/spec/testing.md
- **Decisions:** D-02, D-15, D-11
- **Action:** Tests first, run red. Plan the split first: a pure verdict function takes the two listings and the listings offered after the rescan and returns one typed verdict: the station's device (exactly one of the two gone: the one that went, D-02), or the failure naming both gone or neither gone. The check runs Task 2's rescan bracket for the station's backend and applies the verdict to the device listings of that backend's device field (`query.device_field`). It stores nothing about either listing (D-15). `docs/spec/wizard/wizard.md` §1.5 says the reverse of D-02; D-02 binds, and the wizard text is not edited here.
- **Verify:** `scripts/gate.sh .venv/bin/pytest -m "not live" -q tests/core/test_usb_listings.py` prints `exit=0`, and the file fails at the base. Testing scope: the verdict for first-gone, second-gone, both-gone and neither-gone (one parametrized case each), and one check run against the fake whose rescan drops one listing answering that listing; stop there.

### Task 6: The three checks are served

- **Files:** hqptuner/api/routes/stations.py, tests/api/errors/test_station_check_routes.py, docs/spec/openapi.json, docs/spec/api.md
- **Reads:** hqptuner/api/routes/stations.py, hqptuner/api/routes/config.py#config_refresh, hqptuner/api/deps.py, tests/support/fake_control.py, scripts/fuzz/fuzzgen.py#classify, scripts/gates/check_openapi.py
- **Decisions:** D-01, D-12, D-11
- **Action:** Tests first, run red. Behavior: Refresh devices (bring-up), the IPv6 check and the USB listings check each have a `POST` route in the Plan 1 router, taking what Tasks 3-5 take and answering their typed results with the bracket's readback beside them; a daemon failure answers the refusal the config routes use for a failed daemon call; nothing answers 409 and nothing waits for idle, whether the fake control daemon's State reports playing or stopped (D-01, AC4). `POST`, never `GET`: `fuzzgen.classify` treats every `GET` as a harmless read, and these restart the daemon. Accept the OpenAPI snapshot with `--write`; in `docs/spec/api.md`, add a Station builder checks paragraph naming the three routes, that each runs when called whatever is playing, what each costs (a rescan, or two restarts) and that each restores and reads back.
- **Verify:** `scripts/gate.sh .venv/bin/pytest -m "not live" -q tests/api/errors/test_station_check_routes.py` prints `exit=0`, and the file fails at the base; `scripts/gate.sh .venv/bin/python scripts/gates/check_openapi.py` prints `exit=0`; `scripts/gate.sh make check` prints `exit=0`. Testing scope: each route answering its result with State playing and with State stopped (parametrized), and a daemon failure's code; what each check concludes is Tasks 3-5's; stop there.
