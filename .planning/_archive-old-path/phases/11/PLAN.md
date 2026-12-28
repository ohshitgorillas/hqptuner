---
phase: 11
plan: 1
requirements: []
files:
  - hqptuner/static/components/faceplate/page/DisplayOptions.js
  - hqptuner/static/components/faceplate/Page.js
  - hqptuner/static/components/faceplate/page/SourceMeter.js
  - hqptuner/static/store/faceplate/page/meter.js
  - hqptuner/static/model/gauges/meter/meter-plot.js
  - hqptuner/static/model/gauges/meter/meters.js
  - hqptuner/static/store/ui/prefs.js
  - hqptuner/static/css/meter.css
  - hqptuner/static/css/page.css
  - hqptuner/static/css/popovers.css
  - hqptuner/static/css/tokens.css
  - tests/js/components/faceplate/source-head.test.js
  - tests/js/components/faceplate/display.test.js
  - tests/js/components/faceplate/display-range.test.js
  - tests/js/components/faceplate/display-span.test.js
  - tests/js/components/faceplate/display-meters.test.js
  - tests/js/components/faceplate-page/meter-rangebuttons.test.js
  - tests/js/store/prefs/prefs-rangebuttons.test.js
  - tests/js/store/prefs/prefs-rangebuttons-load.test.js
  - tests/e2e/fit/test_source_header_holds_one_row.py
  - docs/spec/faceplate.md
---

# Phase 11: Spectrum options above the spectrum - Plan 1: Spectrum options on the Source header

## Goal

Range, Frequency span, Meters, Levels floor and VU reference sit on the page Source section's header line, in line with SOURCE, as inline switches the way the spectrogram head carries its options; Display keeps Spectrum style, Colors and Spectrum delay.

## Must be true when done

- After the hairline on the Source header line, before Display, the user sees inline switches for Range and Frequency span, and for Meters, Levels floor and VU reference wherever the Display popover offered that row before, with a stream playing and with none.
- A pick on any of those switches changes the spectrum or the meter exactly as the same pick in the Display popover did, and the switch lights the value in force.
- Opening Display shows Spectrum style, Colors and Spectrum delay only: no Range, Frequency span, Meters, Levels floor, VU reference or Range buttons row.
- The spectrum shows no +/- Range keys in its corner at any display format, even in a browser that had them switched on.
- At 1133x744, 1180x820, 1180x916 and 1366x1024 the Source header is one row: no switch wraps to a second line and none is clipped.
- `docs/spec/faceplate.md` says which options sit on the Source header and which stay in Display, and no longer describes corner Range keys.

## Context

- Locked: D-01 move set, D-02 keys retired, D-03 inline switch form (label, unit, choices at the 28 px view height, `view` styling, no explanation line, nothing stages), D-04 the `.sh` row not `.mhead`, D-05 after the hairline with Display last, D-06 today's show rule (`sourceMeters()`), D-07 labels and units verbatim, D-08 same setters and signals, D-09 every meter state, D-10 drawer untouched, D-11 spec line rewritten whole, D-12 tests-first, D-13 every size in `fit.SIZES`, D-14 nothing else on the row.
- Pattern to follow: the spectrogram head's `Ctl` and `Seg` in `hqptuner/static/components/faceplate/drawers/source/Controls.js` and the `.mctl`, `.eng`, `.u`, `.mblk .seg button` rules in `hqptuner/static/css/meter.css`. Controls.js itself is not edited (D-10).
- Out of scope: Spectrum style, Colors, Spectrum delay; the Source drawer; any new user-facing text; any `CHANGELOG.md` entry (owner-held); any new stored setting; the `.mhead` row.
- Every gate goes through `scripts/gate.sh`. `make check` runs the whole offline suite and pins most of the 18 cores for a few minutes; the e2e runs start chromium and the app for about a minute; `.claude/task-check.sh` rebuilds the image for several minutes. Say so before each run.

## Tasks

### Task 1: The Source header carries the five switches

- **Files:** hqptuner/static/components/faceplate/page/DisplayOptions.js, hqptuner/static/components/faceplate/Page.js, hqptuner/static/css/meter.css, tests/js/components/faceplate/source-head.test.js
- **Reads:** hqptuner/static/components/faceplate/page/DisplayOptions.js#MeterFields, hqptuner/static/components/faceplate/page/DisplayOptions.js#Field, hqptuner/static/components/faceplate/Page.js#BODIES, hqptuner/static/components/faceplate/Page.js#Section, hqptuner/static/components/faceplate/drawers/source/Controls.js#Ctl, hqptuner/static/components/faceplate/drawers/pipelines/parts.js#Seg, hqptuner/static/store/faceplate/page/meter.js#sourceMeters, hqptuner/static/css/meter.css, tests/js/components/faceplate/display-meters.test.js, tests/js/components/faceplate/page.test.js#headHolds, docs/spec/testing.md
- **Decisions:** D-01, D-03, D-04, D-05, D-06, D-07, D-08, D-09, D-14
- **Pins:** tests/js/components/faceplate/page.test.js
- **Action:** Write the header tests first, in `tests/js/components/faceplate/source-head.test.js`, and run them red against the current tree. The behavior they pin, in the owner's terms: the Source header line carries a switch for Range and for Frequency span at every format; it carries Meters where the Source meter offers the pick (Compact and Normal), Levels floor while level bars show and VU reference while VU meters show (so at Expanded both, at Compact and Normal the one following the Meters pick); these show with a stream playing and with none; a pick on each writes the same setting its Display popover row writes today (`setPageRange`, `setFreqSpan`, `setMeters`, `setMeterFloor`, `setVuReference`); each switch lights the value in force. The unit, the lane (`docs/spec/testing.md` rule 15), the cases and values are the test writer's. Then build the switches in `DisplayOptions.js`, beside the popover it already holds, reusing its option lists (`RANGES`, `SPANS`, `METERS`, `FLOORS`, `VU_REFS`) and `Seg` from `drawers/pipelines/parts.js` with `cls="view"` and the same `aria` text `Field` gives (label, then unit). Each switch is the spectrogram head's form: engraved label, unit where it has one, then the choices, on one row, with no explanation line; use the `.mctl`/`.eng`/`.u` markup Controls.js `Ctl` draws so it looks the same, written in DisplayOptions.js (Controls.js stays untouched, D-10). Meters, Levels floor and VU reference follow `sourceMeters()` exactly as `MeterFields` does. Labels and units are character for character the popover's: "Range" with "dB", "Frequency span", "Meters", "Levels floor" with "dBFS", "VU reference" with "dBFS"; add no other text. Give each switch a machine identity (`data-testid`) distinct from the drawer's `meter-*` ids. In `Page.js` `BODIES.source`, the head becomes the switches followed by `DisplayButton`, so they sit after the hairline with Display last; that is the one caller-side change (one call site, `Page.js`). Update `Page.js`'s header comment, which says Source carries Display on its header, and the DisplayOptions.js header comment to name the switches. In `meter.css`, size a seg button in the Source header to `--ctl-h-view` with the same type as `.mblk .seg button` (that rule is scoped to `.mblk`, which the header sits outside, so without a rule the buttons take the 40 px `.seg` default). Leave the popover rows in place; Task 2 removes them.
- **Verify:** `scripts/gate.sh node --import ./tests/js/support/vendor-resolve.js --test tests/js/components/faceplate/source-head.test.js` prints `exit=0`, and the same file run against the pre-change `hqptuner/static` (tests kept, no bare `git stash`) fails, since the base header carries only Display. `scripts/gate.sh npm test` prints `exit=0`. `scripts/gate.sh make check` prints `exit=0`. Testing scope: outcomes are which switches the header carries per format and meter pick, in both meter states, each pick writing its setter and the lit value; the setter-to-spectrum effects are already covered (`tests/js/store/faceplate-page/meter-span.test.js`, `tests/js/components/faceplate-page/meter.test.js`, Frequency span opening at Full in `tests/js/store/freqspan.test.js`), so no new store test; the one-row geometry is Task 5's; testing stops there.

### Task 2: The Display popover keeps Spectrum style, Colors and Spectrum delay only

- **Files:** hqptuner/static/components/faceplate/page/DisplayOptions.js, hqptuner/static/model/gauges/meter/meters.js, tests/js/components/faceplate/display.test.js, tests/js/components/faceplate/display-range.test.js, tests/js/components/faceplate/display-span.test.js, tests/js/components/faceplate/display-meters.test.js
- **Reads:** hqptuner/static/components/faceplate/page/DisplayOptions.js#DisplayOptions, tests/js/components/faceplate/display.test.js, tests/js/components/faceplate/display-delay.test.js
- **Decisions:** D-01, D-02, D-07, D-12
- **Pins:** tests/js/components/faceplate/display.test.js, tests/js/components/faceplate/display-range.test.js, tests/js/components/faceplate/display-span.test.js, tests/js/components/faceplate/display-meters.test.js, tests/js/components/faceplate/display-delay.test.js
- **Action:** Write first, in `display.test.js`, the behavior that the Display popover offers Spectrum style, Colors and Spectrum delay and no row for Range, Frequency span, Meters, Levels floor, VU reference or Range buttons, at every format; run it red against Task 1's commit. Then remove from `DisplayOptions` the Range buttons row, the Range row, the Frequency span row and the `MeterFields` rows, with their explanation lines, and whatever has no reader left after that (`SHOW_HIDE`, `setShown`, the `rangeButtons`/`setRangeButtons` imports, `MeterFields`, `Floor`, `VuReference` and any import only they used; knip and tsc decide). Keep Spectrum style, Colors and Spectrum delay exactly as they are, explanation lines included. Fix the header comment of `hqptuner/static/model/gauges/meter/meters.js`, which says the Display popover offers the Meters pick and the meters' rows: the Source header offers them now. Retire the popover tests whose behavior no longer exists, as D-12 directs, never editing one to pass: `display-range.test.js` (the Range buttons row and the popover Range pick) and `display-span.test.js` and `display-meters.test.js` (popover span, Meters, Levels floor and VU reference picks, each now pinned on the header by Task 1) are deleted, and the Levels floor case in `display.test.js` is removed with its now-unused setup. Update DisplayOptions.js's header comment to what the popover holds now.
- **Verify:** `scripts/gate.sh node --import ./tests/js/support/vendor-resolve.js --test tests/js/components/faceplate/display.test.js tests/js/components/faceplate/display-delay.test.js tests/js/components/faceplate/source-head.test.js` prints `exit=0`, the new popover case failing against Task 1's commit. `git ls-files tests/js/components/faceplate/display-range.test.js tests/js/components/faceplate/display-span.test.js tests/js/components/faceplate/display-meters.test.js` prints nothing after the commit. `scripts/gate.sh make check` prints `exit=0`. Testing scope: one popover-contents case across the formats is AC3's evidence; the remaining style, colors and delay cases already cover what stays; testing stops there.

### Task 3: The spectrum's corner Range keys are retired

- **Files:** hqptuner/static/components/faceplate/page/SourceMeter.js, hqptuner/static/store/faceplate/page/meter.js, hqptuner/static/model/gauges/meter/meter-plot.js, hqptuner/static/css/meter.css, hqptuner/static/css/popovers.css, hqptuner/static/css/tokens.css, tests/js/components/faceplate-page/meter-rangebuttons.test.js
- **Reads:** hqptuner/static/components/faceplate/page/SourceMeter.js#RangeControl, hqptuner/static/components/faceplate/page/SourceMeter.js#Spectrum, hqptuner/static/store/faceplate/page/meter.js#pageMeter, hqptuner/static/model/gauges/meter/meter-plot.js#rangeSteps, tests/js/store/prefs/prefs-rangebuttons-load.test.js
- **Decisions:** D-02
- **Pins:** tests/js/components/faceplate-page/meter-rangebuttons.test.js, tests/js/components/faceplate-page/meter.test.js
- **Action:** Write first the behavior that the spectrum draws no Range keys at any display format, even in a browser whose stored Range buttons choice is shown; drive "shown" through browser storage set before the prefs module loads (the pattern in `prefs-rangebuttons-load.test.js`), not through the `rangeButtons` signal, which Task 4 removes. Put it in `meter-rangebuttons.test.js`, replacing that file's cases, which pin the keys' drawing and dimming and retire with them (D-12); run it red against Task 2's commit. Then remove `RangeStep` and `RangeControl` and their use in `Spectrum` from `SourceMeter.js`, with the `rangeButtons` and `setPageRange` imports, and fix the file's and `Spectrum`'s comments that describe the corner control. The keys were the only readers of the Range steps, so remove `wider` and `narrower` from `PageMeterView` and `pageMeter`, `rangeSteps` from `meter-plot.js` (knip refuses an unread export), and the comment text in both files naming the Ranges a step wider and narrower. Remove the `.mzoom` rules and their comment from `meter.css`, the `[aria-disabled="true"]` half of the `.round.vbtn` rule in `popovers.css` (only the keys set it; Volume's keys use `disabled`, which stays), and `--tap` from `tokens.css`, whose only reader was `.mzoom` (css-dead refuses an unread token).
- **Verify:** `scripts/gate.sh node --import ./tests/js/support/vendor-resolve.js --test tests/js/components/faceplate-page/meter-rangebuttons.test.js tests/js/components/faceplate-page/meter.test.js` prints `exit=0`, the new case failing against Task 2's commit. `grep -rn "mzoom\|rangeSteps\|range-wider\|range-narrower\|var(--tap)" hqptuner/static tests/js` prints nothing outside `tests/js/components/faceplate-page/meter-rangebuttons.test.js`, where the new case may name the keys' test ids to prove no key draws. `scripts/gate.sh make check` prints `exit=0`. Testing scope: one rendered case per display format with the stored choice shown is AC4's evidence; removed code is not tested; testing stops there.

### Task 4: The Range buttons preference is retired

- **Files:** hqptuner/static/store/ui/prefs.js, tests/js/store/prefs/prefs-rangebuttons.test.js, tests/js/store/prefs/prefs-rangebuttons-load.test.js
- **Reads:** hqptuner/static/store/ui/prefs.js#rangeButtons, hqptuner/static/store/ui/prefs.js#setRangeButtons
- **Decisions:** D-02
- **Pins:** tests/js/store/prefs/prefs-rangebuttons.test.js, tests/js/store/prefs/prefs-rangebuttons-load.test.js
- **Action:** Nothing reads or writes the Range buttons choice after Tasks 2 and 3, so remove `rangeButtons`, `setRangeButtons`, `K_RANGE_BUTTONS` and the `rangeButtons` entry of the preferences comment block from `prefs.js`, and delete the two test files that pin only that preference. The planner's call on the stored value: a browser's stored `hqptuner.rangeButtons` is left in storage unread, with no clean-up code, since nothing reads it and removing it would add code for no visible effect. Leave `tests/support/fixtures/safari_paint_schedule.json` as it is: it records a real browser's storage, and Task 3's case already covers a stored shown choice.
- **Verify:** `grep -rn "rangeButtons\|RangeButtons\|RANGE_BUTTONS" hqptuner/static tests/js` prints only Task 3's storage key string in `meter-rangebuttons.test.js`, if the test writer used it. `scripts/gate.sh node --import ./tests/js/support/vendor-resolve.js --test tests/js/components/faceplate-page/meter-rangebuttons.test.js` still prints `exit=0`. `scripts/gate.sh make check` prints `exit=0`. Testing scope: a removal with no behavior of its own; Task 3's case is the regression check; no test is added.

### Task 5: The Source header holds one row at every size

- **Files:** tests/e2e/fit/test_source_header_holds_one_row.py, hqptuner/static/css/page.css, hqptuner/static/css/meter.css
- **Reads:** tests/e2e/support/fit.py, tests/e2e/support/fit.py#load_plate, tests/e2e/spectrogram/test_spectrogram_header_no_scroll_bar_at_quarter_span.py, hqptuner/static/css/page.css, docs/spec/design-system.md
- **Decisions:** D-03, D-05, D-13, D-14
- **Pins:** tests/e2e/fit/test_popovers_park_beside_what_opens_them.py
- **Action:** Write the browser test first: at every size in `fit.SIZES` (it holds 1133x744, 1180x820, 1180x916 and 1366x1024, plus the Auto sizes between them), laid out with `fit.load_plate`, with the most header switches that size shows (at Compact and Normal under each Meters pick, since each shows a different meter row; at Expanded both meter rows show), the Source header is one row: the title, the hairline, every switch and Display share one line, no switch wraps, and no switch or option is clipped or cut off. No stream is needed (D-09). The measure and its cases are the test writer's; follow the bounded-poll and machine-identity notes of the existing fit tests. If it fails, find why before changing anything: a CSS fault (a switch shrinking or the row wrapping where the content fits) is fixed in `page.css` or `meter.css` within `docs/spec/design-system.md`; if the row's content is wider than the header at a size, stop and take the measured widths to the owner as a blocking question, since D-07 fixes the labels and D-03 the form and the way out is the owner's call, never a shrink, a shorter label or a dropped switch.
- **Verify:** `scripts/gate.sh .venv/bin/pytest -m e2e tests/e2e/fit/test_source_header_holds_one_row.py -q` prints `exit=0`; the run against the phase's base commit fails, the header carrying no switches there. If it also passes at Task 4's commit, the report says the one-row property held from Task 1's CSS and that no further bite exists. `scripts/gate.sh .venv/bin/pytest -m e2e tests/e2e/fit -q` prints `exit=0` (the Display popover still parks and fits). Testing scope: geometry exists only in the browser, so one test over `fit.SIZES` and the meter picks is AC5's evidence; testing stops there.

### Task 6: The faceplate spec says where the Source options sit

- **Files:** docs/spec/faceplate.md
- **Reads:** docs/spec/faceplate.md
- **Decisions:** D-02, D-11
- **Action:** The sentences below are the planner's proposal; land them only once the owner has approved them, verbatim, and land an owner rewording instead where given. Rewrite the Source bullet's first sentence pair whole (D-11), keeping the rest of that bullet from "At a narrower Frequency span" on as it is: "**Source** (Auto, Spectrum, or bypassed): the meter's spectrum + levels, no spectrogram. Its header line carries, after the hairline, Range (120 | 150 | 180 | 240 | 300 dB, default 120), Frequency span (Full | 1/2 | 1/4 of the band up to the source Nyquist, opening at Full on every load, never remembered), Meters (Levels | VU) where the meter offers the pick, Levels floor (−48 | −60 | −90 dBFS, default −60) with the level bars and VU reference (−14 | −18 | −20 dBFS, default −18) with the VU meters, each an inline view switch with its label and unit and no help text, then Display, a popover holding Spectrum style (Trace | Bars | Ridges | Aurora | Fade | Flames), Colors (Accent | Retro | Inferno | Viridis | Borealis | Mono) and Spectrum delay (seconds), each with a line saying what it does." Replace the Range-control paragraph whole (D-02 names its "at every size"): "The Range sets the spectrum's span only; the dB axis shows the range, so there is no readout. The levels read from 0 dBFS down to the Levels floor, a preference of its own; the heads carry titles only." Same-cause stale mentions in the same section (rule 10.2, named in the report): in the trace paragraph "the grid, scales and Range keys show" becomes "the grid and scales show"; in the Expanded paragraph "Display holds both Levels floor and VU reference" becomes "the Source header carries both Levels floor and VU reference"; in the Compact / Normal paragraph "picked by Display's Meters" becomes "picked by the header's Meters". Soft-wrapped, one paragraph per line; no em dashes; written with Edit.
- **Verify:** human-verify: the owner approves the five replaced passages before the commit, and the report quotes what landed. `grep -n "Range keys\|Range control\|Display holds\|Display's Meters" docs/spec/faceplate.md` prints nothing. `scripts/gate.sh .venv/bin/pre-commit run --files docs/spec/faceplate.md` prints `exit=0`. Docs-only, so no rebuild. Testing scope: a spec edit; no test.

### Task 7: The owner sees the switches at the hand-back URL

- **Reads:** .claude/skills/hand-back/SKILL.md, .claude/task-check.sh
- **Decisions:** D-03, D-04, D-05, D-09
- **Action:** Load the `hand-back` skill and the host skill for the hand-back URL. Run `bash .claude/task-check.sh` (say first it runs `make check` and rebuilds `hqptuner:dev` for several minutes), then put the URL before the owner at Compact, Normal and Expanded, with a stream and with none. Read every screenshot you take yourself, element by element. Dispatch no reviewer.
- **Verify:** `bash .claude/task-check.sh` passes `make check`, rebuilds `hqptuner:dev` and health-checks `:8090`. human-verify: at the hand-back URL, at Compact, Normal and Expanded, the owner sees Range, Frequency span and the meter switches on the line with SOURCE before Display, each pick working, no corner Range keys, and Display holding Spectrum style, Colors and Spectrum delay (AC7).

## Notes

- Placement choice (D-03, planner's discretion): the switches live in `DisplayOptions.js` beside the popover, so the option lists stay where they are and are not duplicated (jscpd). `Controls.js` is not imported from or edited.
- Beyond the literal D-02 text, Task 3 removes the code only the keys used (`wider`/`narrower` on the page meter view, `rangeSteps`, `.mzoom`, the `aria-disabled` key style, `--tap`), because knip and css-dead refuse it once unread. Task 6 also fixes three same-cause stale phrases outside `:93` and `:97`. Both are named for the owner.
- D-13 lists four sizes and also says "every size in `fit.SIZES`", which holds seven; Task 5 uses `fit.SIZES`, which covers the four AC5 names.
- The fit at 1133 px is unmeasured (flagged Unclear in CONTEXT); Task 5's Verify runs where the answer lives and its Action routes a content-too-wide failure to the owner.
- No `CHANGELOG.md` entry: the changelog is owner-held until handed back, and nothing in this plan writes, edits or drafts one.
