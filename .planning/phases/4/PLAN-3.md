---
phase: 4
plan: 3
depends_on: [1]
requirements: []
files:
  - hqptuner/data/junk-filter-plain-names.json
  - hqptuner/metadata.py
  - tests/support/fixtures/metadata_min/junk-filter-plain-names.json
  - tests/engine/test_metadata.py
  - hqptuner/static/store/schema/output.js
  - types/shared.d.ts
  - tests/js/store/narrow/plainnames-hffilter.test.js
  - hqptuner/static/store/live/model.js
  - tests/js/store/live/live-hffilter-plain.test.js
---

# Phase 4: HF filters from HQPlayer 6.3 - Plan 3: The four new HF filters in plain words

## Goal

On HQPlayer 6.3.0 the HF filter choices work with the engine's new filter list, and each new filter shows in words.

## Must be true when done

- With Option style Simplified and the engine listing the 6.3 HF filters, the HF filter select on the Output tab and on the LIVE page shows `18k lp`, `18k mp`, `20k lp` and `20k mp` as "18k linear phase", "18k minimum phase", "20k linear phase" and "20k minimum phase". This holds in the open list and, in full, in the closed select.
- With Option style Standard, the same select shows the engine's own names unchanged.
- In both styles the HF list is in the engine's order: `none`, `18k lp`, `18k mp`, `20k lp`, `20k mp`, `30k` and so on. Simplified does not move `none` or any other name.
- `none`, `20k`, `30k`, `40k`, `50k`, `2x`, `4x` and `8x` show raw in both styles. On 6.2, which lists `20k`, the select looks as it does today in both styles.
- In Simplified, the HF field takes the plain-names width rule (`.field.plain`), not the 7rem `compact-sm` width, so "20k minimum phase" is not clipped.
- `scripts/gates/check_metadata.py` refuses a data folder whose HF overlay file is missing or lacks its key.

## Context

- Locked: D-02 (words in Simplified only; Standard shows engine tokens), D-04 (a new name-keyed flat overlay on the `*-plain-names.json` pattern, registered in `metadata.OVERLAYS`; the schema entry gains `plainNames`; `short` holds the owner's words in full; only the four new names get entries), D-05 (check the 7rem `sm` width against `docs/design-system.md`), D-09 (tests-first).
- Owner copy, verbatim: "18k linear phase", "18k minimum phase", "20k linear phase", "20k minimum phase". Load the `copy-rules` skill before touching `hqptuner/data/*.json`. No em dashes.
- Pattern: `hqptuner/data/sdm-conversion-plain-names.json` is a flat overlay keyed by its control's settings key, read by `hqptuner/static/store/plainnames.js` `decorateOptions` / `plainClosedLabel`. The `.field.plain .dd-box` rule in `hqptuner/static/css/controls/combobox.css` already widens a plain-annotated field in Simplified.
- CLAUDE.local.md: this checkout has no container. Work here ends at `make check`, with no `/task-check` and no hand-back URL.

## Tasks

### Task 1: The metadata serves an HF filter overlay

- **Files:** hqptuner/data/junk-filter-plain-names.json, hqptuner/metadata.py, tests/support/fixtures/metadata_min/junk-filter-plain-names.json, tests/engine/test_metadata.py
- **Reads:** hqptuner/metadata.py#OVERLAYS, hqptuner/data/sdm-conversion-plain-names.json, tests/engine/test_metadata.py#test_raw_serves_the_filter_plain_names_overlay_under_plain_names, scripts/gates/check_metadata.py#check_files
- **Decisions:** D-04, D-09
- **Pins:** tests/engine/test_metadata.py, tests/gates/test_check_metadata.py
- **Action:** Load `copy-rules` first.
  1. Register `("junk_filter", "junk-filter")` in `OVERLAYS`. The key is the control's own settings key, the way `sdm_conversion` keys its overlay.
  2. Create `hqptuner/data/junk-filter-plain-names.json` as a flat overlay: entries under `junk_filter`, with no `family`, `variant`, `families` or `variants`. In order, it holds `18k lp`, `18k mp`, `20k lp` and `20k mp`. Each entry's `leaf` and `short` are both the owner's words for that name, character for character. Unlike the other overlays, do not shorten `short` (D-04). Give no entry to `none`, `20k`, `30k`, `40k`, `50k`, `2x`, `4x` or `8x`, so each shows its raw name.
  3. Add a `_scope` line stating the file's contract the way the SDM conversion overlay does: no history, no em dashes.
  4. Add the `metadata_min` fixture stub `{"junk_filter": {}}` beside the other stubs. Every overlay file is opened at load, so the offline suite needs it.
  5. Write the test first. `StaticMetadata` serves this overlay under `raw.plain_names`, keyed `junk_filter`. Use a test-owned data folder or the fixture, never the shipped file's words (`docs/testing.md` rule 9). It must go red at HEAD by an assertion failure, not a `KeyError`: read the key in a way that yields a value to assert on.
- **Verify:**
  - Run `.venv/bin/python -c "from pathlib import Path; from hqptuner.metadata import StaticMetadata; e = StaticMetadata(Path('hqptuner/data')).raw.plain_names['junk_filter'].entries; print({k: (v['leaf'], v['short']) for k, v in e.items()})"`. It prints the four names, each paired with its owner words twice. Today it raises `KeyError`.
  - `scripts/gate.sh .venv/bin/python scripts/gates/check_metadata.py` exits 0.
  - Deleting `junk-filter-plain-names.json` from a `/tmp` copy of `hqptuner/data` and running the gate on that copy prints a missing-file line for it. Check by hand, not as a committed test: the gate's per-file check is already pinned generically in `tests/gates/test_check_metadata.py`.
  - `scripts/gate.sh make check` is green.

  Testing scope: one serving test for the new key. The overlay's words are copy, checked by the print above and never asserted in a test. Stop there.

### Task 2: The Output tab's HF select shows the overlay in Simplified

- **Files:** hqptuner/static/store/schema/output.js, hqptuner/static/components/widgets/Field.js, hqptuner/static/store/plainnames.js, types/shared.d.ts, tests/js/store/narrow/plainnames-hffilter.test.js
- **Reads:** hqptuner/static/store/schema/output.js#junk_filter, hqptuner/static/components/widgets/Field.js#widthClasses, hqptuner/static/components/widgets/Field.js#valueLabel, hqptuner/static/store/plainnames.js#decorateOptions, tests/js/store/narrow/plainnames-flat.test.js, docs/design-system.md, hqptuner/static/css/controls/combobox.css
- **Decisions:** D-02, D-04, D-05, D-09
- **Pins:** tests/js/store/narrow/plainnames-flat.test.js, tests/js/components/tabs/conversioncards.test.js, tests/js/components/live/livecompact.test.js
- **Action:** Read `docs/design-system.md` before touching layout.
  1. Write the tests first, at the lowest lane that observes each behavior. Use test-owned overlay words under the `junk_filter` key in `metadata.value.plain_names`, and engine names from a 6.3 `junk_filters` list. Two behaviors:
     - With Simplified on, the HF control's closed label for a known name is the overlay's `short`, and its options carry the overlay's `leaf` as `display`.
     - With Simplified on and a 6.3 list, the HF field's width classes carry the `plain` class. That class is a state-bearing CSS class and is contract, so the test may assert it.
     - With Simplified on and a 6.2 list (`none`, `20k`, `30k` ... with no name the overlay knows), the HF field does not carry `plain` and keeps `compact-sm`, so the 6.2 select looks as it does today. Today `widthClasses` (`Field.js:121`) adds `plain` whenever an entry has `plainNames` and Simplified is on, whatever names the engine lists. Without a change there, step 2 widens the 6.2 select. Where the change sits is the executor's call. Any other field with `plainNames` must keep the class it has today; `tests/js/components/tabs/conversioncards.test.js` pins that.

     - With Simplified on and a 6.3 list, the HF options come out in the engine's order, `none` first, with the four overlay names decorated in place. Every other overlay kind keeps the order it has today; `tests/js/store/narrow/plainnames-flat.test.js` pins that and stays green unedited. Where the HF exception sits is the executor's call.

     The first two and the order test fail at HEAD, where the entry has no `plainNames`. The third passes at HEAD and goes red if step 2 lands without the width change, so run it red against step 2 alone before the width change.
  2. Then give `schema.junk_filter` `plainNames: "junk_filter"`. Keep `compact: "sm"`: Standard still shows short tokens such as "18k lp", which fit 7rem.
  3. Rewrite the comment above `compact` so it covers both styles.
  4. Add the kind to the `plainNames` discriminator comment in `types/shared.d.ts`, so the comment names every kind the schema uses.

  D-05 result to record in the commit message: in Simplified, `.field.plain .dd-box` overrides `compact-sm` (same specificity, later in source order). The closed select then fills its column up to `--w-select`, the same rule the other plain fields already use. So the 17-character "20k minimum phase" is not held to 7rem, and no new width token is needed. Native `select` has no plain rule. That does not matter here: the control carries `desc`, so it renders as a combobox. Standard needs no new test: `decorateOptions` and `plainClosedLabel` return the raw name when the pref is off, and `tests/js/store/narrow/plainnames-flat.test.js` already pins that.
- **Verify:**
  - Run `node --import ./tests/js/support/vendor-resolve.js --test tests/js/store/narrow/plainnames-hffilter.test.js`. It is red at HEAD by assertion failure and green after.
  - `node -e "import('./hqptuner/static/store/schema/output.js').then(m => console.log(m.output.junk_filter.plainNames))"` prints `junk_filter`, the key Task 1 registered. If the import needs the vendor resolver, add `--import ./tests/js/support/vendor-resolve.js`.
  - `scripts/gate.sh make check` is green.
  - human-verify, on the v2 container once this work is ported there and not from this tree: in Simplified at 1280 px, the closed HF select reads "20k minimum phase" in full.

  Testing scope: the two Simplified behaviors above. Standard and unknown names are already pinned generically. Stop there.

### Task 3: The LIVE page's HF select lists the overlay words in Simplified

- **Files:** hqptuner/static/store/live/model.js, tests/js/store/live/live-hffilter-plain.test.js
- **Reads:** hqptuner/static/store/live/model.js#liveModel, hqptuner/static/store/live/chains.js#chainOptions, hqptuner/static/components/live/View.js#closedLabel, tests/js/store/live/live.test.js
- **Decisions:** D-02, D-09
- **Pins:** tests/js/store/live/live.test.js, tests/js/components/live/livecombobox.test.js, tests/js/components/live/liveplayback.test.js
- **Action:** After Task 2, the LIVE page's closed HF select already shows the overlay's `short` (`View.js` `closedLabel`). Its open rows do not: `liveModel`'s `junk` control takes `enumOptions("junk_filters")` undecorated. Write the test first: with Simplified on, a 6.3 `junk_filters` list in `enums`, and a test-owned overlay, `liveModel.value.junk.options` carries the overlay's `leaf` as `display` on a known name. It fails at HEAD. Then decorate the `junk` control's options through `decorateOptions` when the entry carries `plainNames`, as `chains.js` `chainOptions` does for the chain controls. Keep each option's `value` (the list index) and `label` (the engine name) untouched. Writes and the closed label join on those.
- **Verify:** `node --import ./tests/js/support/vendor-resolve.js --test tests/js/store/live/live-hffilter-plain.test.js` is red at HEAD by assertion failure and green after. `scripts/gate.sh make check` is green, `scripts/gate.sh npm test` included. Testing scope: one Simplified decoration case. Standard is identity, already pinned in `plainnames-flat.test.js`. Stop there.

## Notes

- Order: the HF list keeps the engine's order in both styles, `none` first. The owner did not choose the reorder the shared flat-overlay sort would cause (`decorateOptions` puts known names first, unknown names after, pinned in `tests/js/store/narrow/plainnames-flat.test.js`), so Task 2 keeps engine order for the HF filter while every other overlay kind keeps its sort.
- Visual hand-back of the Simplified width happens on the v2 container (CLAUDE.local.md), not from this tree.
