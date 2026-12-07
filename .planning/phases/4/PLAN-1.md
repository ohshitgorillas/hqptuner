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

On HQPlayer 6.3.0 the HF filter choices work with the engine's new filter list, and each new filter shows in words. This plan records the 6.3 list and settles which number the 6.3 engine reports for the engaged HF filter. Every later plan relies on that answer.

## Must be true when done

- `hqptuner/data/engine-enums.json` `junk_filters` holds the eleven 6.3 filters at positions 0 to 10, each with its own engine value.
- A committed read-only probe has run against the 6.3 engine on Opal. With the owner's confirmation of the engaged filter, it names what `State` `filter_junk` reports: the list position or the engine value. It changed nothing on the daemon.
- `docs/protocol.md` and `docs/settings-classification.md` state that 6.3 result, with the probe as its source.

## Context

- Locked: D-07 (the snapshot is edited by hand; `scripts/probes/capture_pcm_enums.py` is not used because it writes `SetMode`).
- Flagged assumption, marked unclear: HQPTuner reads `filter_junk` as a list position and writes `SetJunkFilter` as one (`hqptuner/lanes/live/routing.py` `LIVE_ONLY`, `hqptuner/static/store/ui/options.js` `enumOptions`, `hqptuner/engine/trackcontext.py`). On 6.2 position and value were the same number, so 6.2 never tested this. On 6.3 they differ.
- Host: hqplayerd is live production. Task 2 only reads; no step of this plan writes to the daemon. Calls go through `hqptuner.engine.control.ControlClient`. `scripts/probes/capture_pcm_enums.py` is the pattern.
- Out of scope: the junk-filter advice and auto-pilot (D-03).

## Tasks

### Task 1: The engine snapshot holds the 6.3 HF filter list

- **Files:** hqptuner/data/engine-enums.json
- **Reads:** hqptuner/data/engine-enums.json#junk_filters, scripts/gates/check_metadata.py#check
- **Decisions:** D-07
- **Action:** Replace the `junk_filters` list with the 6.3 list in engine order. Each item keeps the existing `index`/`name`/`value` string shape. Index 0 `none` value 0, 1 `18k lp` value 8, 2 `18k mp` value 9, 3 `20k lp` value 1, 4 `20k mp` value 10, 5 `30k` value 2, 6 `40k` value 3, 7 `50k` value 4, 8 `2x` value 5, 9 `4x` value 6, 10 `8x` value 7. Edit by hand. Never run `capture_pcm_enums.py`, which writes `SetMode` to the live daemon. Leave the header fields (`engine`, `captured`, `mode_at_capture`) and every other list untouched: only the HF list is re-captured, and the others are still the 6.2 capture.
- **Verify:** Run `.venv/bin/python -c "import json; print([(i['index'], i['name'], i['value']) for i in json.load(open('hqptuner/data/engine-enums.json'))['junk_filters']])"`. It prints the eleven tuples above in that order. Today it prints eight, ending `('7', '8x', '7')`. `scripts/gate.sh .venv/bin/python scripts/gates/check_metadata.py` exits 0. Testing scope: this file is a development reference that nothing under `hqptuner/` opens. The printed list is the evidence. No test.

### Task 2: A read-only probe settles which number 6.3 reports for the engaged HF filter

- **Files:** scripts/probes/probe_junk_filter_domain.py
- **Reads:** scripts/probes/capture_pcm_enums.py#main, hqptuner/engine/control.py#ControlClient, docs/protocol.md#SetJunkFilter / GetJunkFilters
- **Action:** The write side needs no probe. HQPTuner sends `SetJunkFilter` the list position, the convention every `Set*` command in `docs/protocol.md` follows (`SetShaping`, `SetRate`), and nothing in 6.3 says that changed. The one open question is what `State` `filter_junk` reports on 6.3: the position or the engine value. Filters and shapers report their engine value, so the HF filter may too, and then the UI would show the wrong filter as engaged. Write a probe on the `capture_pcm_enums.py` pattern that only reads. It connects through `ControlClient`, reads `GetJunkFilters` and prints it, reads `State` and prints `filter_junk`, then prints the filter that number names read as a position and read as a value. It sends no `Set*` command, so it is safe to run while music plays. The owner says which of the two names matches the HF filter HQPlayer shows as engaged. If `none` is engaged, both readings name `none` and the run settles nothing: the owner engages any other HF filter in HQPlayer and the probe runs again. The module docstring states the question, the run date and engine build, and the answer, the way `probe_discover_version.py` records its answer. Stop rule: if `filter_junk` reports the engine value, stop after Task 3 and raise a blocking question to the owner quoting the probe output. Reading a value-domain report is not in this phase's scope, and no later plan of this phase runs on that reading.
- **Verify:** human-verify. Run `.venv/bin/python scripts/probes/probe_junk_filter_domain.py` on Opal. Its output shows the engine's `GetJunkFilters` list, matching Task 1's eleven tuples exactly, the raw `filter_junk`, and the two names it could mean. The owner confirms which name HQPlayer shows. `scripts/gate.sh make check` is green. Testing scope: a probe is a one-off measurement of the live engine. Its printed run is the evidence. No test.

### Task 3: The wire docs state the 6.3 answer

- **Files:** docs/protocol.md, docs/settings-classification.md
- **Reads:** docs/protocol.md#SetJunkFilter / GetJunkFilters, docs/settings-classification.md#Additional live controls on the wire
- **Action:** Use Edit for the Markdown, never the shell, and soft-wrap: one paragraph or list item per line. In `docs/protocol.md`'s `SetJunkFilter / GetJunkFilters` section, state what Task 2 measured on 6.3.0. Say which number `State` `filter_junk` reports, the list position or the engine value. Name `scripts/probes/probe_junk_filter_domain.py` as the source. Note that from 6.3 the list's positions and values differ. Give the `filter_junk` row of the `State` table the same domain. In `docs/settings-classification.md`, update the `SetJunkFilter` row's note to carry the 6.3 result beside the 6.2 one. State wire facts only, with no history of how they were found: `triviajudge` screens every added line.
- **Verify:** `perl -ne 'print if /^### SetJunkFilter/../^### SetConvolution/' docs/protocol.md` shows a line naming 6.3 and the probe script. Today that section names neither. `.venv/bin/python .claude/hooks/md-softwrap.py --check docs/protocol.md docs/settings-classification.md` passes. `.venv/bin/triviajudge-md` flags no added line in either file. Testing scope: documentation only. No test.

## Notes

- Plans 2, 3 and 4 each list this plan in `depends_on`. Each relies on the position reading this plan settles.
