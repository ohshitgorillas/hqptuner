---
phase: 12
plan: 9
requirements:
  - STAT-01
files:
  - hqptuner/static/components/faceplate/drawers/output.js
  - tests/js/components/faceplate-drawers-output/drawers-output-mode.test.js
  - tests/js/components/faceplate-drawers-output/drawers-output-schema.test.js
  - hqptuner/static/store/faceplate/bottom/switcher.js
  - hqptuner/static/components/faceplate/bottom/Switcher.js
  - hqptuner/static/css/switcher.css
  - tests/js/store/faceplate/switcher.test.js
  - tests/js/components/faceplate/switcher.test.js
  - tests/js/support/rendered/switcherwire.js
  - docs/spec/faceplate.md
---

# Phase 12: Station builder - Plan 9: Auto output mode in the Output drawer and the Setting Switcher

## Goal

A user can build a station from scratch in the Station builder, change one, and delete one, as `docs/spec/faceplate.md` "Station builder" describes it. This plan brings Auto back wherever output mode is chosen outside the builder, so the builder's Output mode step (Plan 12) offers what the rest of the app offers.

## Must be true when done

- The Output drawer's Format tab offers PCM, SDM (DSD) and Auto for Output mode, and tapping Auto sets the engine to Auto as tapping PCM sets it to PCM.
- The Setting Switcher's Output mode target shows three slots, PCM, SDM and Auto, the running mode's slot lit, and tapping Auto sets the engine to Auto.
- `docs/spec/faceplate.md` no longer says Auto is offered nowhere: it names the three places Auto is offered.

## Context

- Locked: D-11 (Auto everywhere output mode is chosen: the builder's step, the Output drawer, the Setting Switcher; `docs/spec/faceplate.md` line 116 rewritten).
- Today: `components/faceplate/drawers/output.js` `MODE_OPTIONS` filters Auto out of `MODE_CONTROL`; `store/faceplate/bottom/switcher.js` `MODES` holds two fixed slots and `modeSlots` draws them.
- Copy: the Auto slot's only approved string is the bare label `Auto` (flagged in CONTEXT); it carries no aka line. No other word is written here.
- Out of scope: the builder's Output mode step (Plan 12); any `CHANGELOG.md` entry.

## Tasks

### Task 1: The Output drawer offers Auto for Output mode

- **Files:** hqptuner/static/components/faceplate/drawers/output.js, tests/js/components/faceplate-drawers-output/drawers-output-mode.test.js
- **Reads:** hqptuner/static/components/faceplate/drawers/output.js#MODE_OPTIONS, hqptuner/static/store/schema/options.js#MODE_CONTROL, hqptuner/static/store/schema/options.js#MODE_INDEX, docs/spec/design-system.md
- **Decisions:** D-11
- **Pins:** tests/js/components/faceplate-drawers-output/drawers-output-mode.test.js
- **Action:** Tests first, run red. Behavior: the Format tab's Output mode row offers PCM, SDM (DSD) and Auto in `MODE_CONTROL`'s order, each with the label that list already carries, and a tap on Auto does exactly what a tap on PCM or SDM does, with Auto's value. A daemon already in Auto shows Auto lit. Drop the filter and the comment that justified it (the manual's "usually leads to sub-optimal result" stays in the row's own paragraph, which already quotes manual §4.2 in full). Nothing else in the drawer changes.
- **Verify:** `scripts/gate.sh node --import ./tests/js/support/vendor-resolve.js --test tests/js/components/faceplate-drawers-output/drawers-output-mode.test.js` prints `exit=0`, and the new tests fail on the tree before this task. `HQPTUNER_CHROMIUM=/usr/lib64/chromium-browser/headless_shell scripts/gate.sh .venv/bin/pytest -m e2e --no-cov -q tests/e2e/fit/test_drawers_fit_every_format.py` prints `exit=0`. `scripts/gate.sh make check` prints `exit=0`. Testing scope: the three options in order, Auto lit when the daemon runs Auto, a tap on Auto sending Auto's value; the drawer's other rows are already covered; stop there.

### Task 2: The Setting Switcher's Output mode target holds an Auto slot

- **Files:** hqptuner/static/store/faceplate/bottom/switcher.js, hqptuner/static/components/faceplate/bottom/Switcher.js, hqptuner/static/css/switcher.css, tests/js/store/faceplate/switcher.test.js, tests/js/components/faceplate/switcher.test.js, tests/js/support/rendered/switcherwire.js
- **Reads:** hqptuner/static/store/faceplate/bottom/switcher.js#MODES, hqptuner/static/store/faceplate/bottom/switcher.js#modeSlots, hqptuner/static/components/faceplate/bottom/Switcher.js#slotText, docs/spec/faceplate.md, docs/spec/design-system.md
- **Decisions:** D-11
- **Pins:** tests/js/store/faceplate/switcher.test.js, tests/js/components/faceplate/switcher.test.js
- **Action:** Tests first, run red. Behavior: under the Output mode target the bar shows three fixed slots, PCM, SDM and Auto in that order; the Auto slot's label is `Auto` and it has no aka line; the slot of the mode the engine runs is lit, Auto's included; a tap on Auto writes Auto live the way the other two slots write theirs. The three slots fit the bar at every plate format in the design system's terms; no shortened label, no fit exemption.
- **Verify:** the two switcher test files print `exit=0` through `scripts/gate.sh node --import ./tests/js/support/vendor-resolve.js --test <file>`, and the new tests fail on Task 1's tree. `HQPTUNER_CHROMIUM=/usr/lib64/chromium-browser/headless_shell scripts/gate.sh .venv/bin/pytest -m e2e --no-cov -q tests/e2e/fit` prints `exit=0`. `scripts/gate.sh make check` prints `exit=0`. Testing scope: three slots in order with Auto bare, Auto lit when running, a tap on Auto writing Auto; the other targets are already covered; stop there.

### Task 3: The faceplate spec says where Auto is offered

- **Files:** docs/spec/faceplate.md
- **Reads:** docs/spec/faceplate.md
- **Decisions:** D-11
- **Action:** Rewrite the "No mode control on the page" item so it names Output mode's three homes, the Output drawer's Format tab (PCM | SDM (DSD) | Auto), the Setting Switcher's Output mode target (its two spelled-out slots plus `Auto`) and the Station Builder's Output mode step, and drop the sentence saying Auto is not offered anywhere. The manual's warning stays cited where the item cites §4.2. Markdown through `Edit`, soft-wrapped.
- **Verify:** `grep -c "is not offered anywhere" docs/spec/faceplate.md` prints `0` (it prints `1` before). `.venv/bin/python .claude/hooks/md-softwrap.py --check docs/spec/faceplate.md` exits 0. Testing scope: a doc edit; no test.

## Notes

- This plan shares no source file with the builder plans, so it can run beside Plan 10.
- `make check` and the e2e fit runs pin most of the host's 18 cores for minutes; say so before each runs.
- Open for the owner, not built: whether Auto should gray where the device announced no DSD rate. No decision says so.
