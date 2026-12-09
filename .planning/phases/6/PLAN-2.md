---
phase: 6
plan: 2
depends_on: [1]
requirements: []
files:
  - hqptuner/data/settings.json
  - hqptuner/static/store/schema/postprocess.js
  - tests/js/store/tabmap.test.js
  - tests/js/components/matrix/ringlimit.test.js
  - hqptuner/static/components/matrix/Tab.js
---

# Phase 6: IIR to FIR ringing limit survives - Plan 2: The Max pre-ringing control in the matrix General card

## Goal

The HQPlayer 6.3 matrix setting for the maximum pre-ringing time of IIR to FIR conversion is never lost to an HQPTuner write. This plan gives the user the setting as a "Max pre-ringing" control in the matrix General card, read from HQPlayer's config and written through the restore lane Plan 1 opened, with the manual's text as its tooltip.

## Must be true when done

- The matrix General card shows a "Max pre-ringing" number control directly after IIR to FIR, on every HQPlayer release, with no unit beside it.
- With `<matrix ringlimit="X">` in HQPlayer's config the control shows X; with no `ringlimit` there it is blank, whatever the daemon's own `/matrix` page reports.
- Entering a value from -1 to 1000 (steps of 0.001) stages `matrix_ringlimit` at that value, the pending bar counts it on the Matrix tab, and Apply writes it through the restore lane.
- The control is editable whatever IIR to FIR is set to.
- Hovering the control shows the manual §7 p. 46 text of D-05, verbatim.

## Context

- D-01: shown on every release, no version gate; nothing here reads `/about` or the release. D-03: schema key `matrix_ringlimit`, writing `matrix_ringlimit` (Plan 1's `FIELD_MAP` entry), in the General card after `matrix_iir2fir`, labeled "Max pre-ringing", a number from -1 to 1000 in steps of 0.001, no unit, editable whatever IIR to FIR is set to. D-04: blank when the config has no `ringlimit`, and nothing written until the user sets a value. D-05: the tooltip text, verbatim.
- Copy: the label "Max pre-ringing" (D-03) and the tooltip (D-05) are owner-approved verbatim; no other user-facing string is added. Load the `copy-rules` skill before touching `hqptuner/data/settings.json` or the schema label. Em dashes are forbidden and gated.
- The control catalog gate (`scripts/gates/check_control_catalog.py`, in `make check` and pre-commit) refuses a schema entry with no prose in `settings.json` or no write target in `presetconf`. Plan 1 supplies the write target, Task 1 here supplies the prose, Task 2 adds the schema entry.
- Test policy: `docs/testing.md` binds. Tooltip and label text are copy and are never asserted (rule 9, D-11). `tests/js/store` is at the 30-file directory cap, so new JS tests live in `tests/js/components/matrix/ringlimit.test.js`. Frontend layout is bound by `docs/design-system.md`; read it before touching `Tab.js`.
- This checkout has no container (`CLAUDE.local.md`): work here ends at `make check`; no `/task-check`, no `:8090` hand-back and no reviewer run from this tree.

## Tasks

### Task 1: The ringing limit's label and tooltip prose

- **Files:** hqptuner/data/settings.json
- **Reads:** hqptuner/data/settings.json, scripts/gates/check_control_catalog.py#orphan_prose, hqptuner/metadata_types.py
- **Decisions:** D-03, D-05
- **Action:** Load the `copy-rules` skill first. Add a `matrix_ringlimit` entry to the `dsp` group of `settings.json`, directly after `matrix_iir2fir`, shaped like its neighbours: `label` is exactly `Max pre-ringing`; `tooltip` is exactly the D-05 text, character for character: `When linear phase conversion is requested, it is also possible to define which parametric EQ sections are converted to linear phase, and which ones are left minimum phase. This can be done either by specifying maximum allowed amount of pre-ringing in time (negative value disables this), or within description of each parametric section. The ringing time setting overrides possible value set in the parametric sections.`; `source` is the citation `manual §7, readme §1.11`, matching the neighbouring matrix entries. No `options` key: it is a number. Write no other prose and reword nothing around it. The entry is prose ahead of its control until Task 2, which the catalog gate reports as informational and does not fail.
- **Verify:**
  - `cd /home/atom/dev/hqptuner && .venv/bin/python -c 'import json; e = json.load(open("hqptuner/data/settings.json"))["dsp"]["matrix_ringlimit"]; print(e["label"]); print(e["tooltip"]); print(sorted(e))'` prints `Max pre-ringing`, then the D-05 text exactly as quoted in Action, then `['label', 'source', 'tooltip']`. Before this task it raises `KeyError: 'matrix_ringlimit'`.
  - `cd /home/atom/dev/hqptuner && scripts/gate.sh .venv/bin/python scripts/gates/check_control_catalog.py` exits 0 and its log lists `dsp.matrix_ringlimit` under "prose with no control".
  - `cd /home/atom/dev/hqptuner && scripts/gate.sh make check` exits 0.
  - Testing scope: this is owner copy; its proof is the exact-text readback above, not a test (rule 9 keeps copy out of assertions).

### Task 2: matrix_ringlimit is a Matrix control read from the config file

- **Files:** hqptuner/static/store/schema/postprocess.js, tests/js/store/tabmap.test.js, tests/js/components/matrix/ringlimit.test.js
- **Reads:** hqptuner/static/store/schema/postprocess.js#postprocess, hqptuner/static/store/resolve.js#fileValue, hqptuner/static/store/resolve.js#formValue, hqptuner/static/store/resolve.js#baseline, hqptuner/static/store/resolve.js#formFieldName, hqptuner/static/store/resolve.js#effective, hqptuner/static/store/actions.js#edit, hqptuner/static/components/widgets/Field.js#cfgConstraint, hqptuner/static/components/widgets/Field.js#hoverTitle, hqptuner/static/components/widgets/Field.js#fieldProse, hqptuner/static/store/ui/prefs.js#showDescriptions, tests/js/store/tabmap.test.js#MATRIX_KEYS, tests/js/support/field-harness.js, docs/testing.md#Frontend
- **Decisions:** D-01, D-03, D-04, D-11
- **Pins:** tests/js/store/tabmap.test.js, tests/js/components/chrome/wheelbinding.test.js
- **Action:** Write the tests first in `tests/js/components/matrix/ringlimit.test.js` and run them red against the unchanged schema; the red must be an assertion failure (`docs/testing.md` rule 8). Behaviors the owner wants, one result each: (1) with HQPlayer's config carrying the ringing limit (the `file` half of `/api/config` holding `matrix_ringlimit` at X), the control's value is X; (2) with the config carrying none, the control's value is blank even while the daemon's `/matrix` page reports a value for its `ringlimit` field, because D-03 reads the setting from HQPlayer's config and D-04 makes absent mean blank; (3) entering a value stages `matrix_ringlimit` at that value on the restore lane's buffer. The unit, the lane (rule 15: the store observes all three), the assertions and the values are the test writer's; drive state through the exported store signals and the staging wire as `tests/js/support/field-harness.js` and `tests/js/store/tabmap.test.js` do, never by assigning to the staged buffer. Assert no label or tooltip text (rule 9, D-11). Then add a `matrix_ringlimit` entry to the matrix block of `postprocess.js` directly after `matrix_iir2fir`: label `Max pre-ringing` (owner copy, D-03), group `dsp`, a `number` widget, lane `http`, endpoint `matrix`, field `matrix_ringlimit`, `hoverNote: true`, bounds -1 to 1000 in steps of 0.001 carried on the entry, no unit and no `grayWhen`. `hoverNote: true` is what makes the D-05 text the control's tooltip: in `Field.js`, `hoverTitle` returns `meta.tooltip` for a `hoverNote` entry whatever `showDescriptions` is set to, and `fieldProse` renders no inline `.field-note` for it, whereas a plain entry (like `matrix_expand_hf`) shows its tooltip as an inline note and no hover title while `showDescriptions` is on, its default (`store/ui/prefs.js`). Its baseline comes from the config file only: when the file has no `matrix_ringlimit` the control is blank, never the `/matrix` page's value. The mechanism is `fileTruth: true` with no `formField`: `fileValue` then reads `matrix_ringlimit` from the file half, and `formFieldName` falls back to the staged key `matrix_ringlimit`, which HQPlayer 6.3's `/matrix` page does not carry (it names the field `ringlimit`), so `formValue` finds nothing and the control reads blank; for the same reason `cfgConstraint` returns the entry's own bounds on every release, 6.2 included. `hqptuner/static/store/resolve.js` is not edited and is not in this task's Files. Explain the missing `formField` in the entry's comment in this block's own style, since the block's header comment says the matrix globals carry one. No version gate (D-01). The schema sweep in `tests/js/store/tabmap.test.js` pins the Matrix tab's membership literally and is built to change when a Matrix control is added: add `"matrix_ringlimit"` to `MATRIX_KEYS` in its sorted position, in this same commit, and change nothing else in that file. That is the owner's D-03 control joining the pinned set, not an assertion edited to pass; the return marker raises it with AC6.
- **Verify:**
  - Bite: with `hqptuner/static/store/schema/postprocess.js` restored to HEAD and the new test file kept, `cd /home/atom/dev/hqptuner && scripts/gate.sh node --import ./tests/js/support/vendor-resolve.js --test tests/js/components/matrix/ringlimit.test.js` fails, every new test on an assertion.
  - The same command exits 0 after the change, and `scripts/gate.sh node --import ./tests/js/support/vendor-resolve.js --test tests/js/store/tabmap.test.js` exits 0.
  - `git diff HEAD -- tests/js/store/tabmap.test.js` shows exactly one added line, `"matrix_ringlimit",`, and no removed line.
  - `cd /home/atom/dev/hqptuner && scripts/gate.sh .venv/bin/python scripts/gates/check_control_catalog.py` exits 0 and its log no longer lists `dsp.matrix_ringlimit` under "prose with no control" nor `matrix_ringlimit` under "not exposed by any control".
  - `cd /home/atom/dev/hqptuner && scripts/gate.sh make check` exits 0.
  - Testing scope: outcomes are "config value shown", "absent is blank whatever the page says" and "an entered value stages under `matrix_ringlimit`". None is covered today. The write of a staged value to the XML is Plan 1's, the tab membership is the existing sweep's, and the wheel guard on the number box is `wheelbinding.test.js`'s; none of these is re-tested. Smallest addition: one store-lane test per outcome. Sufficient evidence is the red-then-green run plus `make check` green. Testing stops there: no test of bounds clamping in the browser's own number input, and no copy.

### Task 3: The control sits in the General card after IIR to FIR

- **Files:** hqptuner/static/components/matrix/Tab.js, tests/js/components/matrix/ringlimit.test.js
- **Reads:** hqptuner/static/components/matrix/Tab.js#GlobalCard, hqptuner/static/components/widgets/Field.js#Field, hqptuner/static/components/controls/index.js#NumberBox, tests/js/components/matrix/matrixtab.test.js, tests/js/components/chrome/fielddesc.test.js, tests/js/support/markup.js, tests/js/support/order.js, docs/design-system.md
- **Decisions:** D-01, D-03, D-05
- **Pins:** tests/js/components/matrix/matrixtab.test.js, tests/js/components/chrome/wheelbinding.test.js, tests/js/components/chrome/desc-hovertips.test.js
- **Action:** Read `docs/design-system.md` first. Tests first, added to `tests/js/components/matrix/ringlimit.test.js` and run red against the unchanged `Tab.js` on an assertion. Behaviors the owner wants, one result each: (1) the rendered matrix tab's General card carries the `matrix_ringlimit` control immediately after the `matrix_iir2fir` control; (2) that control is not disabled while IIR to FIR is 0, the setting at which the ringing limit has no effect, which is the case D-03's "editable whatever IIR to FIR is set to" rules on; (3) with `showDescriptions` on, its default (`store/ui/prefs.js`), the control's tooltip is a hover title and not an inline note: the control's row renders no `.field-note` and carries a non-empty `title`. For (3) assert no text, neither the title's nor the note's (rule 9, D-11): its value is copy. Every test first asserts the control is present, so that against the unchanged `Tab.js`, which renders no such control, each fails on that assertion rather than on a property read of a missing element. Select the control by its `data-k` key and the card by its `id`, never by label or tooltip text (rule 9); `tests/js/components/matrix/matrixtab.test.js` shows how this tab is rendered through `MatrixTab` and how order is checked with `tests/js/support/order.js`, and `tests/js/components/chrome/fielddesc.test.js` shows how a row's `.field-note` and hover are read. Then add one `Field` for `matrix_ringlimit` to `GlobalCard` in `Tab.js`, directly after the `matrix_iir2fir` field inside the `.mtx-global` block. Add no caption, note, unit or wrapper: the tooltip reaches the control's hover title from `settings.json` through `Field`'s `hoverNote` path, which Task 2's `hoverNote: true` selects, and no other copy is approved. Add no CSS unless the design system requires it for a number control in this block; if it does, name the rule you followed in the commit message.
- **Verify:**
  - Bite: with `hqptuner/static/components/matrix/Tab.js` restored to HEAD and the test file kept, `cd /home/atom/dev/hqptuner && scripts/gate.sh node --import ./tests/js/support/vendor-resolve.js --test tests/js/components/matrix/ringlimit.test.js` fails on an assertion in each test this task added; the same command exits 0 after the change.
  - Bite of (3) on the flag: with `hoverNote: true` removed from the `matrix_ringlimit` entry in `postprocess.js` (and `Tab.js` kept), the same command fails on an assertion in test (3); restoring the flag makes it pass.
  - The rendered General card's `data-k` order inside `#general` reads `matrix_enabled`, `matrix_engine`, `matrix_expand_hf`, `matrix_iir2fir`, `matrix_ringlimit`, and the `matrix_ringlimit` control renders an `input type="number"` with `min="-1"`, `max="1000"` and `step="0.001"` and no `.unit` element.
  - Hovering the control in the rendered markup carries a `title` holding the D-05 text exactly as Plan 2 Task 1 stored it (checked by reading the markup, never asserted in a test).
  - `cd /home/atom/dev/hqptuner && scripts/gate.sh make check` exits 0, with `git diff --stat HEAD -- tests/` listing only `tests/js/components/matrix/ringlimit.test.js`.
  - Testing scope: outcomes are "placed after IIR to FIR in the General card", "editable at IIR to FIR 0" and "the tooltip is a hover title, not an inline note, at default settings". None is covered today. How a `hoverNote` entry's tooltip reaches the hover title is existing `Field` behavior pinned by `fielddesc.test.js` and is not re-tested; test (3) pins only that this control takes that path, by structure (no `.field-note`, non-empty `title`), never by text. The bounds and absent unit are checked once by reading the rendered markup, not by kept tests, since they restate the schema entry. Testing stops at those three tests.
  - human-verify: this checkout has no container, so the owner sees the control when the commit reaches the `v2` tree's container; nothing is handed back from here.

## Notes

- Clearing the number box after typing stages an empty value, which the restore lane would write as `ringlimit=""`. That is how every `number` control in the schema behaves today and no decision covers it; the return marker raises it for the owner rather than planning a fix.
- `docs/matrix-spec.md`'s "Wire truth (live 6.0.4 form)" table carries no `ringlimit` row; no decision asks for one, so this plan adds none. The return marker raises it.
