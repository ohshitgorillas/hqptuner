PLAN CHECKPOINT: human-verify

Plan: .planning/phases/10/PLAN-5.md

Tasks: 4 of 5

| Task | Commit | Note |
|---|---|---|
| 1 - The HTTP fake can serve HQPlayer's real form | 1ed24a9b | `_real_form` state key serves the 6.2.1 capture on GET /config, backend and channels following state; `_real_file` puts the capture's current sdm_conversion, integrator and pcm_conversion choices on `<engine>` in the backup (the app reads the file once per connection, so the e2e stack starts with it on); `real_form` module fixture in conftest. Default form unchanged; offline suite exit=0 (3742 passed). One-off parse of the served form printed 8 options for `integrator`. |
| 2 - Lists show the form's choices | 604d01e2 | 4 tests (Backend switch, Rate conversion, Remodulator structure, PCM rate conversion). HEAD run exit=0. Base worktree (01eb371e): all 4 fail on their own assertion (`[] == [...]`, the page offers no choices). `_config_reads` counter added to the fake for the fixture's wait. |
| 3 - Channels and DAC bits stage | cca65b37 | 9 tests. HEAD run exit=0. Base worktree: 8 fail on their own assertion (`('manual', {...}) == ('6', {...})`, `'' == '15'`, `{'net_bits': '64'}` against 32 and so on); `test_manual_picked_from_a_layout_stages_nothing` passes at base (holds existing `pickChannelLayout` behavior, no bite proof owed). Each staging case also asserts the layout or value shown before the edit, which is what fails at base. |
| 4 - Output mode in force | 6e097c54 | 3 tests. HEAD run exit=0. Base worktree: all 3 fail on their own assertion, including the SDM-pick test (it first stages PCM, so it fails at base as well as at 286e4273). Against Plan 4 Task 3 (286e4273) the SDM-pick test fails (`(..., {}, None) == ({'mode.value': '1'}, {}, 'nothing_staged')`) and the other two pass. The staged-buffer read became one `staged_changes` conftest fixture shared with Task 3's file (jscpd was over 0.2% with the two copies); Task 3's bite proof ran before that refactor, which changed only the read path. Whole browser suite: 175 passed in four chunks (see open items). |
| 5 - Owner sees the six controls on the live daemon | none | `bash .claude/task-check.sh` PASS: `make check` green (offline 3742 passed, suite 39.8s against bar 37.7s, +2.2s), rebuild result status 0, :8090 served 200. Hand-back URL: http://127.0.0.1:8090 (LAN http://10.0.0.238:8090). A read-only GET of `/api/config` on :8090 shows the six: channels file 2 with bounds 2 to 32 step 1; mode engine 2 (SDM); sdm_conversion file 2 with 3 choices; integrator file 7 with 8 choices; pcm_conversion file 12 with 14 choices; net_bits file 15 and alsa_bits file 24 with bounds 0 to 32 step 1. Owner still to look at the six controls in the browser and run the tenth-dB check (stage Startup volume at a value ending in .5, apply when the engine is idle, read it back). No screenshot taken, no write against the live daemon. |

Deviations: [deviation] Task 2 said each list shows the form's choices in the form's order. The page's default "Option style" is Simplified, which regroups these lists in the plain-names overlay's curated order by design (`store/plainnames.js`), so PCM rate conversion differs from the form's order there. The test sets Standard (`hqptuner.plainNames` = 0) and reads the form's order there; the Simplified order is not pinned.

Open items: Brief's Task 1 Verify `pytest -m "not live"` also selects the e2e suite, which needs HQPTUNER_CHROMIUM from `hqpcreds`; ran the Makefile's offline target `make pytest-offline` (marker `not live and not e2e`) instead, exit=0.

Open items: `scripts/gate.sh make test-e2e` was killed at the host's 600 s test watchdog (exit 124, no verdict); ran the same suite as four `pytest -m e2e --no-cov -q` chunks of files, 38 + 24 + 79 + 34 = 175 passed, each exit=0.

Open items: `real_form` costs about three polls of the app's `/config` read on each switch, so each module that uses it adds a few seconds; the lists test file takes about 25 s for four tests.

Open items: declined a fuller fake that reflects DAC bits and the other form numbers into the config file; the staging cases never apply a DAC bits edit, so only backend and channels follow state.

Open items: the first full-suite probe was `pytest -m "not live"` piped into `tail`, which the repo rule forbids; no result was relied on from it.
