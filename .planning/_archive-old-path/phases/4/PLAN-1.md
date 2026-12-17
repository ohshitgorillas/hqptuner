---
phase: 4
plan: 1
requirements: []
files:
  - hqptuner/data/engine-enums.json
  - docs/protocol.md
---

# Phase 4: HF filters from HQPlayer 6.3 - Plan 1: HQPlayer 6.3's HF filter list and what the engine reports for it

## Goal

On HQPlayer 6.3.0 the HF filter choices work with the engine's new filter list, and each new filter shows in words. This plan records the 6.3 list and notes in the wire docs that its positions and values differ. HQPTuner keeps sending and reading the HF filter as a list position, as it does today.

## Must be true when done

- `hqptuner/data/engine-enums.json` `junk_filters` holds the eleven 6.3 filters at positions 0 to 10, each with its own engine value.
- `docs/protocol.md` notes that from 6.3 the `GetJunkFilters` list's positions and values differ.

## Context

- Locked: D-07 (the snapshot is edited by hand; `scripts/probes/capture_pcm_enums.py` is not used because it writes `SetMode`).
- HQPTuner reads `filter_junk` as a list position and writes `SetJunkFilter` as one (`hqptuner/lanes/live/routing.py` `LIVE_ONLY`, `hqptuner/static/store/ui/options.js` `enumOptions`, `hqptuner/engine/trackcontext.py`). This phase keeps that.
- Host: hqplayerd is live production. No step of this plan touches it.
- Out of scope: the junk-filter advice and auto-pilot (D-03).

## Tasks

### Task 1: The engine snapshot holds the 6.3 HF filter list

- **Files:** hqptuner/data/engine-enums.json
- **Reads:** hqptuner/data/engine-enums.json#junk_filters, scripts/gates/check_metadata.py#check
- **Decisions:** D-07
- **Action:** Replace the `junk_filters` list with the 6.3 list in engine order. Each item keeps the existing `index`/`name`/`value` string shape. Index 0 `none` value 0, 1 `18k lp` value 8, 2 `18k mp` value 9, 3 `20k lp` value 1, 4 `20k mp` value 10, 5 `30k` value 2, 6 `40k` value 3, 7 `50k` value 4, 8 `2x` value 5, 9 `4x` value 6, 10 `8x` value 7. Edit by hand. Never run `capture_pcm_enums.py`, which writes `SetMode` to the live daemon. Leave the header fields (`engine`, `captured`, `mode_at_capture`) and every other list untouched: only the HF list is re-captured, and the others are still the 6.2 capture.
- **Verify:** Run `.venv/bin/python -c "import json; print([(i['index'], i['name'], i['value']) for i in json.load(open('hqptuner/data/engine-enums.json'))['junk_filters']])"`. It prints the eleven tuples above in that order. Today it prints eight, ending `('7', '8x', '7')`. `scripts/gate.sh .venv/bin/python scripts/gates/check_metadata.py` exits 0. Testing scope: this file is a development reference that nothing under `hqptuner/` opens. The printed list is the evidence. No test.

### Task 2: The wire docs note the 6.3 list

- **Files:** docs/protocol.md
- **Reads:** docs/protocol.md#SetJunkFilter / GetJunkFilters
- **Action:** Use Edit for the Markdown, never the shell, and soft-wrap: one paragraph or list item per line. In `docs/protocol.md`'s `SetJunkFilter / GetJunkFilters` section, note that from 6.3.0 the list's positions and values differ (`20k lp` is position 3, value 1). State wire facts only, with no history of how they were found: `triviajudge` screens every added line.
- **Verify:** `perl -ne 'print if /^### SetJunkFilter/../^### SetConvolution/' docs/protocol.md` shows a line naming 6.3. Today that section does not. `.venv/bin/python .claude/hooks/md-softwrap.py --check docs/protocol.md` passes. `.venv/bin/triviajudge-md` flags no added line. Testing scope: documentation only. No test.

## Notes

- Plans 2, 3 and 4 each list this plan in `depends_on`. Each relies on the 6.3 list Task 1 records.
