PLAN CHECKPOINT: human-verify

Plan: .planning/phases/10/PLAN-5.md

Tasks: 4 of 5

| Task | Commit | Note |
|---|---|---|
| 1 - The HTTP fake can serve HQPlayer's real form | 1ed24a9b | `_real_form` state key serves the 6.2.1 capture on GET /config, backend and channels following state; `_real_file` puts the capture's current sdm_conversion, integrator and pcm_conversion choices on `<engine>` in the backup. Default form unchanged. |
| 2 - Lists show the form's choices | 604d01e2 | 4 tests. HEAD run exit=0. Base worktree: all 4 fail on their own assertion. |
| 3 - Channels and DAC bits stage | cca65b37 | 9 tests. HEAD run exit=0. Base worktree: 8 fail on their own assertion; `test_manual_picked_from_a_layout_stages_nothing` holds existing `pickChannelLayout` behavior (no bite proof owed). |
| 4 - Output mode in force | 6e097c54 | 3 tests. HEAD run exit=0; bite proofs at base and at Plan 4 Task 3 (286e4273) as the brief asks. |
| 5 - Owner sees the six controls on the live daemon | none (checkpoint) | First human-verify FAILED on three controls ("dither reads empty, pcm 1x and nx filters still empty"). Repair below, committed as 701f6596; task-check re-run PASS; owner to look again. |
| 5 repair - off chain setting shows its File value | 701f6596 | Cause (coordinator-measured, confirmed): `filter1x`, `filter` and `dither` were served `engine: null`, `show: "engine"` while SDM was loaded, so the page showed nothing. Fix, server side only: `off_chain(view, row)` in `core/fieldvalues.py` (the Engine has a chain loaded and the row belongs to the other one, from the current-generation view's `loaded_chain()`); `_field` in `core/fieldreadings.py` serves such a row with `show: "file"`, `lane: "restore"`, `restarts: true`. An Engine whose chain is unknown (State and Status unread, or not current) leaves every row on the chain, so a setting not read yet behaves as before. `lane: "restore"` is what makes the existing client `stagedSlot` stage the pick in the http buffer in the File domain (the live bucket would have been hidden by `pending_fields` off chain and sent a `SetFilter` index of the unloaded chain); no client file changed. Docs: `docs/spec/api.md` (the `engine`/`show` paragraphs and a new paragraph defining off chain), `docs/spec/faceplate.md` (Lanes bullet). `docs/spec/openapi.json` unchanged (the enums are the same). No user-facing text, label, caption or changelog entry written. |

Tests (tests/core/test_field_readings.py, written first): 12 new cases. Red run against the unchanged code: 3 failed, 58 passed: `test_a_setting_off_the_loaded_chain_shows_its_file_value[2-oversampling-file]`, `[0-filter-file]`, and `test_a_setting_off_the_loaded_chain_writes_through_the_restore_lane[oversampling-expected1]`. After the fix: 85 passed across test_field_readings.py and test_config_reading.py. The "not read yet keeps the Engine store" cases (never read, broken Engine; both fields) and `test_an_off_chain_pick_is_staged_in_the_file_domain` pass at base and after: they pin the boundary the owner drew (not read is not off chain) and existing staging behavior, so no bite proof is owed for them (characterization).

Gate: `scripts/gate.sh bash .claude/task-check.sh` exit=0 (log /tmp/gate-bash-15L8vTtH.log): `make check` green (offline 3754 passed, suite 41.4s against bar 37.7s, +3.7s, inside the 5 s allowance), `hqptuner:dev` rebuilt from the working tree and serving :8090. The first run failed `check_docs.py` (api.md lines 33 and 37 over 700 characters); fixed by moving the new prose into its own paragraph, then re-run green. Footprint: make check ran many cores for about three minutes, twice (the first stopped at the docs gate), and the rebuild one container build; no process of mine remains.

Read-only GET of `/api/config` on :8090 after the rebuild, daemon in SDM mode: `filter1x` file 47, `filter` file 40, `dither` file 9, each `engine: null`, `show: file`, `lane: restore`, `restarts: true`, with 70, 70 and 10 choices. On chain, `oversampling1x`, `oversampling`, `modulator` and `mode` still `show: engine`, `lane: live`. Hand-back URL: http://127.0.0.1:8090 (LAN http://10.0.0.238:8090). No write against the live daemon, no screenshot taken.

Owner still to look at the six controls (Output Channels, Output mode, Rate conversion, Remodulator structure, PCM rate conversion, DAC bits) plus the three that failed (PCM 1x filter, PCM Nx filter, dither), and run the tenth-dB check themselves when the engine is idle: stage Startup volume at a value ending in .5, apply, read it back (the CONTEXT flag that HQPlayer may refuse or round a tenth-dB value on restore).

Deviations: [deviation] Task 2 said each list shows the form's choices in the form's order. The page's default "Option style" is Simplified, which regroups these lists in the plain-names overlay's curated order by design (`store/plainnames.js`), so PCM rate conversion differs from the form's order there. The test sets Standard (`hqptuner.plainNames` = 0) and reads the form's order there; the Simplified order is not pinned.

Open items: Brief's Task 1 Verify `pytest -m "not live"` also selects the e2e suite, which needs HQPTUNER_CHROMIUM from `hqpcreds`; ran the Makefile's offline target `make pytest-offline` instead, exit=0.

Open items: `scripts/gate.sh make test-e2e` was killed at the host's 600 s test watchdog (exit 124, no verdict); ran the same suite as four `pytest -m e2e --no-cov -q` chunks, 175 passed, each exit=0. Not re-run for the repair: the repair touches the served reading only and the e2e stack serves the fake's default-mode forms.

Open items: `real_form` costs about three polls of the app's `/config` read on each switch; the lists test file takes about 25 s for four tests.

Open items: declined a fuller fake that reflects DAC bits and the other form numbers into the config file; the staging cases never apply a DAC bits edit.

Open items: slips against the repo rule on gate output: the first full-suite probe of the earlier dispatch, and two `scripts/gate.sh pytest ...` runs of this dispatch, were piped into `head`/`tail`. The log lines were read for the exit code and the three failing names only; the verdicts relied on come from the gate's own `exit=` line and the later unpiped task-check run.

Open items: the repair is server-side; `hqptuner/static/model/store/reading.js` and the JS tests are untouched because `shownOf` already follows the served `show`. No browser-level test covers an off-chain pick (the e2e fake holds one mode at a time); the owner's look at the three controls is the check. The restart mark (`restarts: true`) now rides these three controls when their chain is off; whether the drawer draws it was not looked at.

Open items: declined a client-side change to read null-engine as off chain: the ruling asks for the two to be told apart, and the server holds the evidence (`loaded_chain()` of the current-generation view).
