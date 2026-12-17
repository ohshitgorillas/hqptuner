---
phase: 4
plan: 4
depends_on: [1, 3]
requirements: []
files:
  - hqptuner/static/store/prose.js
  - hqptuner/static/store/schema/output.js
  - hqptuner/data/settings.json
  - hqptuner/static/store/live/model.js
  - tests/js/store/live/prose-hffilter.test.js
---

# Phase 4: HF filters from HQPlayer 6.3 - Plan 4: Each HF filter shows its own description

## Goal

On HQPlayer 6.3.0 the HF filter choices work with the engine's new filter list. Each option's description is found by the filter's name, not by where the engine lists it.

## Must be true when done

- With the engine listing the 6.3 HF filters, each option in the HF select shows its own description, in the open list's hover tip and under the closed select. The four new filters show the D-06 texts. `none`, `30k`, `40k`, `50k`, `2x`, `4x` and `8x` show today's texts.
- With the engine listing the 6.2 HF filters (`20k` at value 1), every option shows the same description as today.
- An HF filter name that `settings.json` does not carry shows no description. Nothing falls back to another filter's text by position.
- The other `desc: "config"` controls (integrator, noise filter, SDM and PCM conversion, and the post-process controls) still look up their per-value prose by form value.

## Context

- Locked: D-06 (descriptions by engine name; today's text stays for `none`, `20k`, `30k`, `40k`, `50k`, `2x`, `4x`, `8x`; the four new texts verbatim), D-09 (tests-first).
- Today `hqptuner/data/settings.json` `output.junk_filter.options` is keyed "0" to "7", and `hqptuner/static/store/prose.js` `selectionDescription` / `optionDescription` look up `desc: "config"` prose by `String(value)`. For the HF select that value is the list index (`hqptuner/static/store/ui/options.js` `enumOptions`). On 6.3 position 1 is `18k lp`, so the lookup returns the 20k text there.
- Load the `copy-rules` skill before touching `settings.json`. The D-06 texts are owner copy, verbatim. No em dashes.
- Runs after Plan 3, which shares `output.js` and `model.js`.

## Tasks

### Task 1: HF filter descriptions are looked up by engine name

- **Files:** hqptuner/static/store/prose.js, hqptuner/static/store/schema/output.js, hqptuner/data/settings.json, hqptuner/static/store/live/model.js, tests/js/store/live/prose-hffilter.test.js
- **Reads:** hqptuner/static/store/prose.js#selectionDescription, hqptuner/static/store/prose.js#optionDescription, hqptuner/static/store/schema/output.js#junk_filter, hqptuner/data/settings.json#junk_filter, tests/js/store/prose-options.test.js
- **Decisions:** D-06, D-09
- **Pins:** tests/js/store/prose-options.test.js, tests/js/store/prose-notes.test.js, tests/js/components/controls/combobox-plainquiet.test.js, tests/js/components/live/liveplayback.test.js
- **Action:**
  1. Write the tests first, through `optionDescription` and `selectionDescription` with `schema.junk_filter`. Use test-owned prose keyed by engine name, plus decoy prose keyed by position, so only a name lookup passes. Three behaviors:
     - On a 6.3 list, the option at position 1 named `18k lp` gets the `18k lp` prose.
     - On a 6.2 list, the option named `20k` gets the `20k` prose.
     - A name the prose does not carry gets "".

     The first fails at HEAD.
  2. Then make the HF control's per-option prose key on the option's label, the engine name, instead of its value. Use a `desc` value of its own on `schema.junk_filter`, or another switch on that entry. Leave every other `desc: "config"` control's value-keyed lookup unchanged, as `prose-options.test.js` pins. If you add a new `desc` value, check every reader of `entry.desc` still behaves: `components/binder.js`, `components/widgets/Field.js`, `components/live/View.js` and `store/live/chains.js`.
  3. In `settings.json`, re-key `output.junk_filter.options` from "0" to "7" to `none`, `20k`, `30k`, `40k`, `50k`, `2x`, `4x`, `8x`, keeping each text exactly as it is.
  4. Rewrite the `liveModel` `junk` comment, which says its per-option prose is keyed by the list index, and the matching comment above `schema.junk_filter`, so both state the name lookup.
- **Verify:**
  - `node --import ./tests/js/support/vendor-resolve.js --test tests/js/store/live/prose-hffilter.test.js`: the position-1 case is red at HEAD by assertion failure, and all are green after.
  - `.venv/bin/python -c "import json; print(sorted(json.load(open('hqptuner/data/settings.json'))['output']['junk_filter']['options']))"` prints the eight names. Today it prints "0" to "7".
  - `git diff -U0 hqptuner/data/settings.json` shows only keys changed, no text.
  - `scripts/gate.sh make check` is green.

  Testing scope: the three behaviors above cover AC3's lookup and AC4's description half. The texts themselves are copy and are never asserted. Stop there.

### Task 2: The four new HF filters carry the owner's descriptions

- **Files:** hqptuner/data/settings.json
- **Reads:** hqptuner/data/settings.json#junk_filter
- **Decisions:** D-06
- **Action:** Load `copy-rules`. Add four entries to `output.junk_filter.options`, keyed by engine name, each text character for character:
  - `18k lp`: "Useful for cleaning up RedBook and higher resolution content with distorted and noisy highest frequencies. It will place a very sharp roll-off (brickwall) linear phase filter at 18 kHz."
  - `18k mp`: "Minimum phase version of the 18 kHz filter, with no pre-ringing."
  - `20k lp`: "Useful for cleaning up fake hi-res content when such is observed through metering. It will place a sharp roll-off linear phase filter at 20 kHz."
  - `20k mp`: "Minimum phase version of the 20 kHz filter, with no pre-ringing."

  Leave the `20k` text untouched: 6.2 still lists `20k`. Leave the control's `label`, `tooltip` and `source` untouched.
- **Verify:**
  - Run `.venv/bin/python -c "import json; o = json.load(open('hqptuner/data/settings.json'))['output']['junk_filter']['options']; print([o.get(k) for k in ('18k lp', '18k mp', '20k lp', '20k mp')])"`. It prints the four D-06 texts exactly. Today it prints four `None`.
  - `scripts/gate.sh .venv/bin/python scripts/gates/check_metadata.py` exits 0.
  - `scripts/gate.sh make check` is green, the em-dash gate included.

  Testing scope: copy only. The print is the evidence, with no test (`docs/testing.md` rule 9).

## Notes

- The other tests (`livecombobox`, `liveblocks`, `liveview`, `live-enumbusy`, `livecompact`, `liveplayback`) give `junk_filter` index-keyed `options` that none of them asserts on. After Task 1 those fixtures no longer match the shape `settings.json` uses. No assertion depends on them, so this plan leaves them alone.
