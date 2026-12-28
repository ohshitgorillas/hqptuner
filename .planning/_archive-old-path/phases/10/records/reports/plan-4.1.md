PLAN CHECKPOINT: structural

Plan: .planning/phases/10/PLAN-4.md

Tasks: 1 of 4

| Task | Commit | Note |
|---|---|---|
| 1 - The Output mode control lists the modes by their engine index | 5f5b14e | `MODE_INDEX`, `MODE_CONTROL` in `store/schema/options.js`; `MODES` unchanged. New `drawers-output-mode.test.js` (2 cases) red before, green after. |
| 2 - Every PCM or SDM comparison reads the engine index | not committed | Source and in-lease tests done and green; one out-of-lease line blocks the commit (below). |

Checkpoint, Task 2: the full JS suite (`scripts/gate.sh make test-js`) has exactly one red test, `test_the_take_button_is_disabled_unless_the_row_can_take` in `tests/js/components/faceplate-builders/rows.test.js`. It reads `liveNow().mode`, which now turns the Engine index into the record's `pcm`, `sdm` or `auto`. Its rig, `wireEngine` in `tests/js/support/rendered/builderwire.js`, defaults the served mode to `"pcm"` (the form domain), so the engine's mode now reads as nothing and the Mode row cannot take. Neither file is in the plan's `files:` lease. The fix is one line: `mode = "pcm"` becomes `mode = "1"` in `wireEngine`'s default. With that line applied, rows.test.js, rail.test.js and builder.test.js pass (checked), and the full suite has no other red. The edit is left applied and uncommitted in the working tree so the lease can be extended to `tests/js/support/rendered/builderwire.js` and the task committed.

Working tree after the checkpoint, all uncommitted, all for Task 2: `hqptuner/static/store/alerts/shaperfit.js`, `hqptuner/static/store/faceplate/builders/snapshot.js`, `hqptuner/static/store/narrow/devicecaps.js`, `hqptuner/static/store/narrow/match.js`, `hqptuner/static/store/schema/gray.js`, `hqptuner/static/store/schema/options.js` (`modeOfIndex`), `hqptuner/static/store/schema/output.js` (`liveKey: "mode"`), `tests/js/store/guards/mode-domain.test.js` (new, 5 cases, red before), `tests/js/store/guards/shaperfit-mode-gate.test.js`, `tests/js/store/faceplate-builders/snapshot.test.js`, `tests/js/store/faceplate-lists/rate-floor.test.js`, `tests/js/store/narrow/devicecaps-fallback.test.js` (seeds moved, one fallback case added), `tests/js/store/narrow/narrowing-rate.test.js`, `tests/js/support/shaperfit-fixtures.js`, and the out-of-lease `tests/js/support/rendered/builderwire.js`. Prettier, eslint, tsc and knip are clean on them.

Deviations: none

Open items: Task 3's first half landed early. `output_mode` gained `liveKey: "mode"` in Task 2's tree, because the shaper-fit fixture now serves the mode as the server does (live lane, Engine index) and a staged mode under the empty key made every other no-`liveKey` live entry (for example `modulator`) read the staged mode as its own value, so the staged-mode shaper-fit cases could not pass without it. Task 3's mode-pick case will therefore not be red against Task 2; its bite is shown by removing that line. The same cross-read is a symptom of the Task 3 fault for the other no-`liveKey` rows.

Open items: `test_the_mode_row_offers_pcm_and_sdm_only` (Task 1) asserted `data-v` of `["pcm","sdm"]`; D-11 makes it `["1","2"]`, so its expected values moved with the domain, intent unchanged.

Open items: the devicecaps fallback suite had no case that the SDM-to-PCM mode fallback stages anything, so migrating its seeds alone would have left the fallback unpinned; one case was added (red against the old comparison, checked).

Open items: the trace the plan asked for: the Output drawer does not honor `grayWhen: isSdm` and `grayWhen: isPcm` on `pcm_rate` and `sdm_rate`. The rate dial reads no gray reason (`store/faceplate/drawers/output.js` header, and nothing under `components/faceplate/drawers/output/` calls `grayReason` or a control's `gray`), the two rates are drawn only by the dial, and `adviseWhen` is read nowhere. No ungray test was added, since it could not fail. `control.js`'s gray context `mode` is read by no predicate, so it is unchanged.
