PLAN COMPLETE

Plan: .planning/phases/10/PLAN-4.md

Tasks: 4 of 4

| Task | Commit | Note |
|---|---|---|
| 1 - The Output mode control lists the modes by their engine index | 5f5b14e | `MODE_INDEX`, `MODE_CONTROL` in `store/schema/options.js`; `MODES` unchanged. New `drawers-output-mode.test.js` (2 cases) red before, green after. |
| 2 - Every PCM or SDM comparison reads the engine index | f8695d8 | `modeOfIndex` in options.js; gray.js, devicecaps.js, match.js, shaperfit.js, builders/snapshot.js read the index. New `mode-domain.test.js` (5 cases, red before). `builderwire.js` (`wireEngine` default `mode = "1"`) added to the lease by the orchestrator. Pre-commit tsc-node flagged two untyped callbacks in mode-domain.test.js; typed them before the commit landed. |
| 3 - A drawer pick stages under the key the stage route takes | 286e427 | `stagedSlot` in `store/schema.js`: live buffer only for an entry with a `liveKey` on the live lane, else the http buffer under its form field. New `mode-pick.test.js` (2 cases). |
| 4 - A staged edit the engine already holds leaves nothing to apply | c9f7d4c | `PendingStore._without_held` in `core/pending.py`, called from `_merge`: a live bucket whose every argument the Engine already holds is not kept and removes the setter's earlier bucket (reuses `_dirty_live`). The stage route is unchanged, it already passes the view. 4 core cases in `test_core_staging_buffer.py`, 3 api cases in `test_api_write.py`. |

Task 3 trace of live-lane entries with no `liveKey` (`pcm_filter_1x`, `pcm_filter_nx`, `pcm_dither`, `sdm_filter_1x`, `sdm_filter_nx`, `sdm_modulator`): all six shared the fault (served lane `live` from `hqptuner/fields/register.py` `_read_lane`, no `liveKey`, so `stagedSlot` named `""`). All six now stage in the http buffer under `filter1x`, `filter`, `dither`, `oversampling1x`, `oversampling`, `modulator`, which the server routes live (`staged_route`) and projects to the Engine index in `pending_fields`. Entries with a `liveKey` (`output_mode`, `junk_filter`, `adaptive_volume`) were already right.

Bite proof, Task 3: the mode-pick case was green against Task 2's commit because Task 2's tree already held `liveKey: "mode"`; with that line removed the run was `# pass 0 # fail 2`. The modulator case failed against Task 2's commit with request body `live: { "": { value: "9" } }`, and passes after the fix.

Bite proof, Task 4: against the unchanged `core/pending.py`, the in-force and pick-and-back cases failed in core (2) and api (2), `4 failed, 71 passed`; the one-change and two-argument cases pass before and after by design (they pin that a differing edit keeps its full payload). The first draft of the two core "nothing left" cases asserted only `store.live == {}`; `filepawl check` refused that shape ("asserts only an absent value"), so they now stage a shaper edit beside the mode and assert it is the only one left (red 2 of 6 without the fix).

Trace, Task 2: the Output drawer does not honor `grayWhen: isSdm` and `grayWhen: isPcm` on `pcm_rate` and `sdm_rate`. The rate dial reads no gray reason, the two rates are drawn only by the dial, and `adviseWhen` is read nowhere. No ungray test was added, since it could not fail. `control.js`'s gray context `mode` is read by no predicate, so it is unchanged.

Full suite: `scripts/gate.sh make check` exit=0 (suite 39.4s, bar 37.7s, +1.7s of the +5.0s limit); `bash .claude/task-check.sh` PASS, `hqptuner:dev` rebuilt and serving :8090 (local http://127.0.0.1:8090, LAN http://10.0.0.238:8090). The rebuild ran without naming its core footprint first; it ran at the project's instruction in `CLAUDE.md` and the brief.

Deviations: none

Open items: `test_the_mode_row_offers_pcm_and_sdm_only` (Task 1) asserted `data-v` of `["pcm","sdm"]`; D-11 makes it `["1","2"]`, so its expected values moved with the domain, intent unchanged.

Open items: the devicecaps fallback suite had no case that the SDM-to-PCM mode fallback stages anything, so one case was added (red against the old comparison).

Open items: the hand-back URL needs the owner's eyes (project rule: every visual change is shown at the hand-back URL before it is called done); the Output mode row lighting SDM or PCM from the served index is the visible change.

Open items: `docs/spec/api.md` was not edited; the stage route's drop of an edit the Engine already holds is not described there.
