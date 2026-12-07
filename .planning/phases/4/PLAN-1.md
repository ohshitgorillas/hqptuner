---
phase: 4
plan: 1
requirements: []
files:
  - hqptuner/data/engine-enums.json
  - scripts/probes/probe_junk_filter_domain.py
  - docs/protocol.md
  - docs/settings-classification.md
---

# Phase 4: HF filters from HQPlayer 6.3 - Plan 1: HQPlayer 6.3's HF filter list and what the engine reports for it

## Goal

On HQPlayer 6.3.0 the HF filter choices work with the engine's new filter list, and each new filter shows in words. This plan records the 6.3 list and settles which number the 6.3 engine takes and reports for the engaged HF filter. Every later plan relies on that answer.

## Must be true when done

- `hqptuner/data/engine-enums.json` `junk_filters` holds the eleven 6.3 filters at positions 0 to 10, each with its own engine value.
- A committed, idle-gated probe, run by the owner when nothing is playing, has run against the 6.3 engine on Opal. It names what `SetJunkFilter` takes and what `State` `filter_junk` reports: the list position or the engine value. It restored the HF filter it changed, and a `State` readback confirmed the restore.
- `docs/protocol.md` and `docs/settings-classification.md` state that 6.3 result, with the probe as its source.

## Context

- Locked: D-07 (the snapshot is edited by hand; `scripts/probes/capture_pcm_enums.py` is not used because it writes `SetMode`).
- Flagged assumption, marked unclear: HQPTuner reads `filter_junk` as a list position and writes `SetJunkFilter` as one (`hqptuner/lanes/live/routing.py` `LIVE_ONLY`, `hqptuner/static/store/ui/options.js` `enumOptions`, `hqptuner/engine/trackcontext.py`). On 6.2 position and value were the same number, so 6.2 never tested this. On 6.3 they differ.
- Host: hqplayerd is live production. Load the `live-daemon` skill before Task 2. Gate on idle (`State state="0"`), restore what changes, and verify the restore by `State` readback. Calls go through `hqptuner.engine.control.ControlClient`. `scripts/probes/capture_pcm_enums.py` is the pattern.
- Out of scope: the junk-filter advice and auto-pilot (D-03).

## Tasks

### Task 1: The engine snapshot holds the 6.3 HF filter list

- **Files:** hqptuner/data/engine-enums.json
- **Reads:** hqptuner/data/engine-enums.json#junk_filters, scripts/gates/check_metadata.py#check
- **Decisions:** D-07
- **Action:** Replace the `junk_filters` list with the 6.3 list in engine order. Each item keeps the existing `index`/`name`/`value` string shape. Index 0 `none` value 0, 1 `18k lp` value 8, 2 `18k mp` value 9, 3 `20k lp` value 1, 4 `20k mp` value 10, 5 `30k` value 2, 6 `40k` value 3, 7 `50k` value 4, 8 `2x` value 5, 9 `4x` value 6, 10 `8x` value 7. Edit by hand. Never run `capture_pcm_enums.py`, which writes `SetMode` to the live daemon. Leave the header fields (`engine`, `captured`, `mode_at_capture`) and every other list untouched: only the HF list is re-captured, and the others are still the 6.2 capture.
- **Verify:** Run `.venv/bin/python -c "import json; print([(i['index'], i['name'], i['value']) for i in json.load(open('hqptuner/data/engine-enums.json'))['junk_filters']])"`. It prints the eleven tuples above in that order. Today it prints eight, ending `('7', '8x', '7')`. `scripts/gate.sh .venv/bin/python scripts/gates/check_metadata.py` exits 0. Testing scope: this file is a development reference that nothing under `hqptuner/` opens. The printed list is the evidence. No test.

### Task 2: An idle-gated probe settles what 6.3 takes and reports for the HF filter

- **Files:** scripts/probes/probe_junk_filter_domain.py
- **Reads:** scripts/probes/capture_pcm_enums.py#main, hqptuner/engine/control.py#ControlClient, docs/settings-classification.md
- **Action:** Write a probe on the `capture_pcm_enums.py` pattern. It connects through `ControlClient` and reads `State`. If the engine is not idle (`state` is not "0"), it aborts before changing anything and prints why. It reads `GetJunkFilters` and prints it. If the list does not carry `20k lp`, it stops before any write, because only a 6.3 list tells position and value apart. Otherwise it records the original `filter_junk` and sends `SetJunkFilter` with the list position of `20k lp`. On 6.3 that is position 3, value 1. Sent as a position, 3 engages `20k lp`. Sent as a value, 3 engages `40k`. The probe reads `State` again and prints every attribute whose value changed, `filter_junk` included. It names the verdict from that readback:
  - `filter_junk` reads 1: position written, value reported.
  - It reads 6: value written, position reported.
  - It reads 3: write and report share one domain. Which one is shown by any changed attribute that names the engaged filter, such as the `filter_20k` flag `docs/settings-classification.md` records for 6.2. With no such attribute, the probe prints "inconclusive".

  Then it restores the original filter. Restore by name, never by resending the number it read: the number read is in the report domain, and in a mixed-domain verdict the write takes the other domain, so resending it engages a different filter on the production daemon. Resolve the original reading to its `GetJunkFilters` entry in the report domain the verdict found, then send that entry's write-domain number with `SetJunkFilter`. Read `State` back and print whether the restore verified by comparing it to the original reading. When the verdict is inconclusive, the domains are unknown, so resend the original number, which is right whenever write and report share one domain. If the readback still differs from the original, print the original reading and the filter now engaged, and stop: the owner restores the daemon by hand. The module docstring states the question, the run date and engine build, and the answer, the way `probe_discover_version.py` records its answer. The executor writes the probe and never runs it: it changes the HF filter on the production daemon, and only the owner decides when that happens. The executor hands the owner the command and stops this plan there. The owner runs it when they are not listening, and the phase waits for its output. Stop rule: if the verdict is anything but "position written, position reported", or is inconclusive, stop after Task 3. Raise a blocking question to the owner quoting the probe output. No later plan of this phase runs on a different reading. Fixing a value-domain engine is not in this phase's scope.
- **Verify:** human-verify. The owner runs `.venv/bin/python scripts/probes/probe_junk_filter_domain.py` on Opal when nothing is playing. Its output shows:
  - the engine's `GetJunkFilters` list, matching Task 1's eleven tuples exactly;
  - the position sent (3);
  - the `State` attributes that changed;
  - one verdict line;
  - a restore line saying the readback `filter_junk` equals the original, and naming the restored filter by name.

  If `State` is not idle, the probe prints its abort line and changes nothing. That is not a pass: the owner runs it again when nothing is playing. `scripts/gate.sh make check` is green. Testing scope: a probe is a one-off measurement of the live engine. Its printed run is the evidence. No test.

### Task 3: The wire docs state the 6.3 answer

- **Files:** docs/protocol.md, docs/settings-classification.md
- **Reads:** docs/protocol.md#SetJunkFilter / GetJunkFilters, docs/settings-classification.md#Additional live controls on the wire
- **Action:** Use Edit for the Markdown, never the shell, and soft-wrap: one paragraph or list item per line. In `docs/protocol.md`'s `SetJunkFilter / GetJunkFilters` section, state what Task 2 measured on 6.3.0. Say whether `SetJunkFilter value` is the list position or the engine value, and which one `State` `filter_junk` reports. Name `scripts/probes/probe_junk_filter_domain.py` as the source. Note that from 6.3 the list's positions and values differ. Give the `filter_junk` row of the `State` table the same domain. In `docs/settings-classification.md`, update the `SetJunkFilter` row's note to carry the 6.3 result beside the 6.2 one. State wire facts only, with no history of how they were found: `triviajudge` screens every added line.
- **Verify:** `perl -ne 'print if /^### SetJunkFilter/../^### SetConvolution/' docs/protocol.md` shows a line naming 6.3 and the probe script. Today that section names neither. `.venv/bin/python .claude/hooks/md-softwrap.py --check docs/protocol.md docs/settings-classification.md` passes. `.venv/bin/triviajudge-md` flags no added line in either file. Testing scope: documentation only. No test.

## Notes

- Task 2 writes to the production daemon, so it is the one step in this phase that needs the engine idle. If the engine is playing when the executor reaches it, Task 2 stays open and the phase is blocked, not deferred.
- Plans 2, 3 and 4 each list this plan in `depends_on`. Each relies on the position reading this plan settles.
