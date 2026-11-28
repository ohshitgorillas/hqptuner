---
phase: 12
plan: 8
depends_on: [1, 2, 3, 4, 5, 6, 7]
requirements:
  - STAT-01
  - STAT-02
files:
  - hqptuner/static/components/faceplate/builders/StationOverview.js
  - hqptuner/static/store/faceplate/builders/station.js
  - hqptuner/static/css/builder.css
  - tests/js/components/faceplate-builders/station.test.js
  - hqptuner/static/store/faceplate/builders/station-data.js
  - .filepawl.toml
  - hqptuner/static/components/faceplate/builders/StationRates.js
  - hqptuner/static/components/faceplate/builders/StationHardware.js
  - hqptuner/static/components/faceplate/builders/StationSteps.js
  - hqptuner/static/components/faceplate/builders/StationChecks.js
  - hqptuner/static/components/faceplate/builders/StationDevice.js
  - hqptuner/static/components/faceplate/builders/StationBuilder.js
  - tests/js/components/faceplate-builders/station-steps.test.js
  - tests/js/components/faceplate-builders/station-device.test.js
  - tests/js/components/faceplate-builders/station-rates.test.js
  - tests/js/components/faceplate-builders/station-hardware.test.js
  - tests/js/components/faceplate-builders/builder.test.js
  - docs/spec/faceplate.md
---

# Phase 12: Station builder - Plan 8: The Overview whole, the copy approved, the hand-back

## Goal

A user can build a station from scratch in the Station builder, change one, and delete one, as `docs/spec/faceplate.md` "Station builder" describes it. This plan completes the Overview, lands the owner's approved copy with no line left marked DRAFT, and puts the whole builder in front of the owner against the live daemon.

## Must be true when done

- The Overview shows the wizard's intro beside the chain picture with Volume and Output lit, what the station holds with `›` to each step, then Matrix profiles with `›` to the Profile builder.
- Start from scratch opens a New station at its first step; Change something opens the shown station's first step.
- Every line of builder copy is the owner's approved wording, and no builder line is marked DRAFT.
- At the hand-back URL the owner builds a station from scratch, changes one, renames one and deletes one against the live daemon, and the five checks run on tap.

## Context

- Locked: D-17 (the Profile builder's grammar), D-19 (copy verbatim, no line ships marked DRAFT), D-10 (no Delete on the loaded station), D-01, D-05.
- Patterns: `ProfileOverview.js` `holds`, `holdRow`, `chainPicture` (with `store/faceplate/chain.js` `railStages` and `railNow`), the foot's Start from scratch and Change something.
- The owner's approval is the gate for Task 3: agent copy is a proposal until signed off, character for character (`copy-rules`). Utility strings (button text, units, option names) do not need sign-off; prose, titles, captions, cost lines, hints and questions do.
- Out of scope: any `CHANGELOG.md` entry (the v2 changelog is the owner's alone); `docs/spec/wizard/wizard.md`'s §1.5 wording (D-02 records the owner's correction; editing the wizard spec is not in this phase's scope); reviewers (owner-commissioned only).
- `.claude/task-check.sh` runs `make check`, rebuilds `hqptuner:dev` and health-checks `:8090`; it pins most of the 18 cores for several minutes. Say so before it runs.

## Tasks

### Task 1: The Overview's intro, chain picture and holds

- **Files:** hqptuner/static/components/faceplate/builders/StationOverview.js, hqptuner/static/css/builder.css, tests/js/components/faceplate-builders/station.test.js
- **Reads:** hqptuner/static/components/faceplate/builders/ProfileOverview.js#holds, hqptuner/static/components/faceplate/builders/ProfileOverview.js#chainPicture, hqptuner/static/store/faceplate/chain.js#railStages, docs/spec/faceplate.md, docs/spec/design-system.md
- **Decisions:** D-17
- **Action:** Component tests first, run red. Behavior: the Overview shows the wizard's intro (Plan 6's copy) beside the chain picture, whose Volume and Output stages read lit as the station's part; under the intro, what the station holds, one row per step with its answer or `Skipped` and `›` opening that step. Follow `ProfileOverview.js` and its classes; `builder.css` only where they do not fit.
- **Verify:** `scripts/gate.sh node --import ./tests/js/support/vendor-resolve.js --test tests/js/components/faceplate-builders/station.test.js` prints `exit=0`, and the new tests fail against Plan 7's tree. Testing scope: Volume and Output lit and no other stage, a hold's `›` opening its step; stop there.

### Task 2: The Overview's ways in: Matrix profiles, Start from scratch, Change something

- **Files:** hqptuner/static/components/faceplate/builders/StationOverview.js, hqptuner/static/store/faceplate/builders/station.js, hqptuner/static/css/builder.css, tests/js/components/faceplate-builders/station.test.js
- **Reads:** hqptuner/static/components/faceplate/builders/ProfileOverview.js#foot, hqptuner/static/store/faceplate/view.js#showBody, hqptuner/static/store/faceplate/builders/profile.js#scratch, docs/spec/faceplate.md, docs/spec/design-system.md
- **Decisions:** D-17, D-05, D-10
- **Action:** Component tests first, run red. Behavior: under what the station holds, Matrix profiles, whose `›` swaps the body to the Profile builder (`showBody("profile")`); the foot gains Start from scratch (opens the New station, D-05's base, at the first step) and Change something (opens the shown station's first step), ahead of Plan 1's Delete and Plan 3's Discard and Save. Follow `ProfileOverview.js` and its classes; `builder.css` only where they do not fit.
- **Verify:** `scripts/gate.sh node --import ./tests/js/support/vendor-resolve.js --test tests/js/components/faceplate-builders/station.test.js` prints `exit=0`, and the new tests fail against Task 1's tree. `scripts/gate.sh .venv/bin/pytest -m e2e tests/e2e/fit/test_views_fit_every_format.py` prints `exit=0`. Testing scope: Matrix profiles swapping to the Profile builder, Start from scratch landing on New at Name, Change something landing on the shown station at Name; stop there.

### Task 3: The owner approves the builder's copy and no line stays marked DRAFT

- **Files:** hqptuner/static/store/faceplate/builders/station-data.js, hqptuner/static/components/faceplate/builders/StationRates.js, hqptuner/static/components/faceplate/builders/StationHardware.js
- **Reads:** hqptuner/static/store/faceplate/builders/station-data.js, docs/spec/wizard/wizard.md, .claude/skills/copy-rules/SKILL.md
- **Decisions:** D-19, D-02
- **Action:** Load `copy-rules`. Put every line in `station-data.js` that carries a `// DRAFT` mark before the owner as a short list, each with where it shows and, for the corrected USB listings lines, the wizard's original beside it and the D-02 reason; list separately the wizard lines where `preset` became `station` and the silent "possbile" fix, so the owner sees every change to the wizard's wording. Land the owner's approved wording character for character, then remove every DRAFT mark. A line the owner rejects without new wording stays out of the build and the task stays open; nothing ships marked.
- **Verify:** human-verify: the owner's approval of each listed line, in their own words, is quoted in the task's commit message body. `grep -c "DRAFT" hqptuner/static/store/faceplate/builders/station-data.js` prints `0`, which it does not before this task. `scripts/gate.sh make check` prints `exit=0` (the em-dash gate included). Testing scope: copy is data; no test asserts it.

### Task 4: A new station says once that the engine will restart, and the steps carry no cost lines

- **Files:** hqptuner/static/store/faceplate/builders/station-data.js, hqptuner/static/store/faceplate/builders/station.js, hqptuner/static/components/faceplate/builders/StationBuilder.js, hqptuner/static/components/faceplate/builders/StationSteps.js, hqptuner/static/components/faceplate/builders/StationChecks.js, hqptuner/static/components/faceplate/builders/StationDevice.js, tests/js/components/faceplate-builders/station-steps.test.js, tests/js/components/faceplate-builders/station-device.test.js, tests/js/components/faceplate-builders/builder.test.js, docs/spec/faceplate.md
- **Reads:** hqptuner/static/store/signals.js, docs/spec/faceplate.md, docs/spec/design-system.md, .claude/skills/copy-rules/SKILL.md
- **Decisions:** D-19
- **Action:** Tests first, run red. Behavior, the owner's ruling of 2026-11-28: when a new station is started while playback is running, the builder says once, up front, `Building a station restarts the engine several times. We recommend stopping playback first.` (owner-approved, verbatim). With no playback running it says nothing. It is a line, not a gate: nothing is disabled, nothing waits, and every action proceeds as before. The per-step cost lines go: the one under Refresh devices and under the USB listings button, the IPv6 step's and the Connection step's. A skipped step prints no line saying it was skipped (the owner rejected both "Skipped:" guide lines): the walk just skips it. `docs/spec/faceplate.md` "Station builder" says the same.
- **Verify:** the touched component test files print `exit=0` through `scripts/gate.sh`, and the new tests fail against Task 3's tree. `scripts/gate.sh make check` prints `exit=0`. Testing scope: the line shown for a new station while playing, absent while not playing and absent for Change something; stop there.

### Task 5: The owner builds, changes, renames and deletes a station at the hand-back URL

- **Files:** hqptuner/static/store/faceplate/builders/station-data.js
- **Reads:** .claude/skills/hand-back/SKILL.md, .claude/skills/live-daemon/SKILL.md, .claude/task-check.sh
- **Decisions:** D-01, D-11, D-10, D-07
- **Action:** Load `hand-back`. Run `bash .claude/task-check.sh` and give the owner the hand-back URL it prints. Read every screenshot you take with your own eyes, element by element, before handing back. Ask the owner, in their own browser against the live daemon, to: build a New station through all ten steps and save it; change a station that is not loaded and save (no restart); save the loaded station (the cost shown, then the restart); rename a station; delete a station that is not loaded; tap each of the five checks, with music playing if they choose, and see the daemon back on its config after each. Do not tap anything against the live daemon yourself. A defect the owner reports goes back to the plan task it belongs to; this task edits `station-data.js` only if the owner changes approved copy while looking, and then only to land their words verbatim.
- **Verify:** human-verify: `.claude/task-check.sh` prints its health check passing and the hand-back URL; the owner says, in their own words, that the build, change, rename, delete and the five checks behaved as the Station builder spec says (AC7). Testing scope: the owner's eyes and the live daemon; no automated test.

## Notes

- Plan 8 holds the copy approval and the hand-back because both need every earlier plan in place; it carries no test-pin edits, since each earlier plan's pin edits landed with the behavior that changed them (a commit may not carry a failing gate).
