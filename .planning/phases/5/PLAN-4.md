---
phase: 5
plan: 4
depends_on: [1, 2, 3]
requirements: []
files:
  - hqptuner/static/components/matrix/StageEditor.js
  - tests/js/components/matrix/stageeditor-phase.test.js
  - tests/js/components/matrix/matrixstageeditor.test.js
  - tests/js/components/chrome/wheelbinding.test.js
  - CHANGELOG.md
---

# Phase 5: EQ sections keep their phase choice - Plan 4: The stage editor's p select, the control-count pins and the changelog line

## Goal

A parametric EQ section carrying HQPlayer 6.3's per-section phase argument keeps it through HQPTuner, the stage editor can set, change and clear it, and the release notes say so in the owner's words. This is the phase's last plan: it holds the edits to existing test pins and the changelog entry.

## Must be true when done

- No test in `matrixstageeditor.test.js` or `wheelbinding.test.js` turns red because the stage editor, or any other component those files mount, renders one control more or one fewer; every reshaped test still fails on the defect it exists to catch, and the wheel cases still refuse to pass vacuously.
- Docked on an IIR section of a known type, the stage editor shows a select labeled `p` with the options `none`, `linear` and `minimum`, showing the section's current choice.
- Choosing `linear` writes `p=l` into the section text, choosing `minimum` writes `p=m`, and choosing `none` removes `p`.
- A wheel over the `p` select changes nothing.
- `CHANGELOG.md` `[Unreleased]` `### Added` holds the owner's line `- **Parametric EQ stages can now be linear or minimum phase.**` verbatim, and this phase adds no other changelog line.
- `make check` is green after every task's commit.

## Context

- D-10 is settled by the owner's ruling recorded under Notes. The count pins are not bumped to new numbers; they are reshaped into the behavior they serve or deleted. Task 1 does that before the select exists, so the select in Task 2 turns nothing red and every commit stays green.
- D-02: the select is modeled on `RiaaEditor`'s `subsonic` select: a `label.mtx-arg` holding a `span` and a `select` with `onWheel=${wheelGuard}`, committing through `commit`. Label `p`, options `none`, `linear`, `minimum`, utility strings the owner corrects in the browser. Load `copy-rules` before writing them.
- Plans 1 to 3 already made `editedStage` keep `p` and delete an argument patched to `""`, so `commit({ p: "" })` removes `p`.
- Read `docs/design-system.md` before the markup; the existing `.mtx-arg` rules in `hqptuner/static/css/features/matrix.css` style the select, so no CSS changes.
- This checkout has no container (`CLAUDE.local.md`): work ends at `make check`; no `/task-check`, no hand-back URL. Every gate run goes through `scripts/gate.sh`.

## Tasks

### Task 1: The stage editor and wheel suites stop pinning how many controls render

- **Files:** tests/js/components/matrix/matrixstageeditor.test.js, tests/js/components/chrome/wheelbinding.test.js
- **Reads:** tests/js/components/matrix/matrixstageeditor.test.js#argCount, tests/js/components/chrome/wheelbinding.test.js#wheelOverEverything, tests/js/support/wheel.js#controlsIn, docs/testing.md#Core rules
- **Decisions:** D-10
- **Pins:** tests/js/components/matrix/matrixstageeditor.test.js, tests/js/components/chrome/wheelbinding.test.js
- **Action:** This task edits existing tests under the owner's D-10 ruling recorded under Notes, and under that ruling only. It changes no production code.

  The pins in scope, all one cause (`~/dev/CLAUDE.md` 10.2): the four `argCount(...)` exact-count assertions in `matrixstageeditor.test.js`, in `test_a_peak_stage_renders_one_input_per_schema_argument`, `test_a_first_order_lowpass_renders_only_its_frequency_argument`, `test_an_unknown_iir_type_renders_no_argument_inputs` and `test_a_delay_stage_renders_all_four_delay_arguments`; and the exact `controls` count that `wheelOverEverything` in `wheelbinding.test.js` checks against the drivable controls it finds. That check is passed ten numeric literals and, at four more call sites, `MATRIX_CONTROLS` and `CROSSFEED_CONTROLS`; all fourteen go through the one comparison, so they are one pin site and are reshaped together. Two lines below it, the same helper compares `formValues(...).count` to an exact `values` number passed at six call sites; that is the same pin on readable values, near-identical and same-cause, and it is reshaped in the same pass. Each pins how many controls a component renders, which is the owner's decision and not a bug (`docs/testing.md` rule 11).

  For each `argCount` pin, write the bug report its failure would file. Where a real bug stands behind it (for example an argument the type needs gets no input, or an unknown type gets argument inputs), reshape the test into that behavior. Where another test already constrains everything it guards, delete it (rule 12). For the wheel helper, the count's real job is stopping a case from passing vacuously (rule 10, and the file's own head comment): keep that job and drop the exact count, for `controls` and for `values` alike. The shape, assertions and values are the test writer's (CLAUDE.md "A plan names the behavior, not the test"); the constraints are one assertion per test (rule 2), no copy in assertions or selectors (rule 9; argument names such as `f`, `q` and `bw` are HQPlayer wire identifiers, the editor's labels around them are not), and every reshaped test discriminates (rule 10). Do not bump any count to a new number.

  Keep the comments true. The file-head comment of `wheelbinding.test.js` says every case states how many controls it drove, and the helper's comment says `controls` and `values` are checked; rewrite those sentences to say what the reshaped guard does. Change no other comment.

  Rule 8: these tests guard existing behavior, so no red run against pre-change code exists; state the characterization exemption in the hand-back. Run `scripts/gate.sh make check` green and commit the two paths.
- **Verify:**
  - Count independence, by a throwaway probe never committed: add to `IirEditor` a second `label.mtx-arg` holding a `select` with `onWheel=${wheelGuard}` and two options, then run `scripts/gate.sh node --import ./tests/js/support/vendor-resolve.js --test tests/js/components/matrix/matrixstageeditor.test.js tests/js/components/chrome/wheelbinding.test.js`. Before this task it prints a non-zero exit (the peak, lp1 and unknown-type `argCount` pins and the stage-editor wheel case go red). After this task it prints `exit=0`. Revert the probe; `git diff -- hqptuner/` is empty.
  - Non-vacuity, by a throwaway probe never committed: make `StageEditor` render its panel with no `select` in it. The stage-editor wheel cases fail by the helper throwing, not by passing; revert the probe.
  - Each reshaped test fails on the wrong implementation the hand-back names for it (one throwaway mutation per reshaped test, reverted); each deleted test is named in the hand-back with the test that already constrains what it guarded.
  - No assertion left in `matrixstageeditor.test.js` compares a control count to a fixed number, and `wheelOverEverything` no longer compares the drivable count to an exact `controls` number or the readable-value count to an exact `values` number; no count was bumped. `git diff HEAD~1 --stat` lists only the two test files.
  - `scripts/gate.sh make check` prints `exit=0`.

  Testing scope: outcome is "adding or removing a control turns no test red, and the guarded defects still do". The existing tests already cover the behaviors; this task only removes the count from them. No new test is added beyond a reshape. Sufficient evidence is the two throwaway probes plus `make check` green. Testing stops there. Effort: two existing files, no fixtures.

### Task 2: The IIR stage editor offers a p select that sets, changes and clears p

- **Files:** hqptuner/static/components/matrix/StageEditor.js, tests/js/components/matrix/stageeditor-phase.test.js, tests/js/components/chrome/wheelbinding.test.js
- **Reads:** hqptuner/static/components/matrix/StageEditor.js#IirEditor, hqptuner/static/components/matrix/StageEditor.js#RiaaEditor, tests/js/components/matrix/stageeditor-kind-remove.test.js#handlerOf, tests/js/components/chrome/wheelbinding.test.js#stageEditor, docs/design-system.md
- **Decisions:** D-02, D-09, D-10
- **Pins:** tests/js/components/matrix/matrixstageeditor.test.js, tests/js/components/chrome/wheelbinding.test.js, tests/js/components/matrix/stageeditor-kind-remove.test.js
- **Action:** Write the new tests first in `tests/js/components/matrix/stageeditor-phase.test.js`, driving the select's `onChange` through the `renderTree` seam the way `stageeditor-kind-remove.test.js` drives the kind picker, and capturing what `replaceStages` receives. Behaviors, one result each (D-09, AC5): the `p` control sets `p` on a section without it; it changes `p` from one value to the other; it clears `p`. The option values `l`, `m` and `""` are wire values and may be used to find and drive the select; the label `p` and the words `none`, `linear` and `minimum` are copy and are never asserted or used as selectors (D-10, `docs/testing.md` rule 9). The null stub for the bite run is `IirEditor` without the select, so a handler lookup finds nothing; per rule 8 that is the new-surface case, and the obligation is discharged by naming that stub in the hand-back.

  Then add the select to `IirEditor`, after the schema argument inputs, so the type picker stays the first select in the panel. Render it only when the stage's type is a key of `IIR_TYPES`, so an unknown type keeps rendering no argument controls; this is a discretion choice, recorded here: `p` belongs to the 11 IIR types (D-04). Wrap it in a `label` with class `mtx-arg`, the `span` reading `p`, and the select carrying `onWheel=${wheelGuard}`. Its value is the section's `p`, with an absent `p` showing `none`, and its `onChange` commits `{ p: value }`. Options in order: `none` with value `""`, `linear` with value `l`, `minimum` with value `m`. Keep the JSDoc types strict for `tsc --checkJs`. If `jscpd` flags the select against `RiaaEditor`'s, factor the shared shape into one component in this file. Never write an exemption (hard rule).

  In `wheelbinding.test.js`, change comments only: the coverage list in the file-head comment and the comment above the stage-editor cases name the stage editor's selects, and they now name the `p` select too. No code line of that file changes; Task 1 already made the stage-editor wheel case drive every drivable select the panel renders, so it drives the `p` select with no edit.

  Run `scripts/gate.sh make check` green and commit the declared paths.
- **Verify:**
  - The new tests in `tests/js/components/matrix/stageeditor-phase.test.js` pass, and each fails against `IirEditor` without the select.
  - Driving the select's `onChange` with `l` on `iir:type=peak;f=1000;q=1;g=-3` hands `replaceStages` a chain serializing to `iir:type=peak;f=1000;q=1;g=-3;p=l`; with `""` on `iir:type=peak;f=1000;q=1;g=-3;p=m` it serializes to `iir:type=peak;f=1000;q=1;g=-3`. Today no such select renders.
  - With the select's `onWheel=${wheelGuard}` removed (throwaway, reverted), `test_a_wheel_over_the_stage_kind_and_type_pickers_replaces_no_stage` goes red; with it in place it is green.
  - `git diff HEAD~1 -- tests/js/components/matrix/matrixstageeditor.test.js` is empty, and `git diff HEAD~1 -- tests/js/components/chrome/wheelbinding.test.js` changes comment lines only.
  - `scripts/gate.sh make check` prints `exit=0`.

  Testing scope: outcomes are "sets", "changes", "clears" (AC5) and "a wheel over it changes nothing". Nothing covers the first three today; the wheel guard is covered by the existing stage-editor wheel case, which after Task 1 drives every drivable select in the panel. Smallest addition: the three `onChange` behaviors at the rendered-component lane, the lowest that observes the select. Sufficient evidence is those green plus `make check`. Testing stops there; no per-type sweep, since one `IirEditor` serves every type. Effort: reuse the existing `renderTree` seam; no new fixtures.

### Task 3: The changelog announces linear or minimum phase EQ stages

- **Files:** CHANGELOG.md
- **Reads:** CHANGELOG.md#[Unreleased], CONTRIBUTING.md, scripts/gates/check_changelog.py
- **Action:** Load `copy-rules`. Using Edit, never the shell, add exactly this owner-approved line as the last item of `### Added` under `## [Unreleased]`, directly after the line beginning `- **Support for HQPlayer 6.3's new high-frequency filters**`, character for character: `- **Parametric EQ stages can now be linear or minimum phase.**` Add no other line for this phase and change no existing line. Run `scripts/gate.sh make check` green and commit `CHANGELOG.md`.
- **Verify:**
  - `grep -cxF -- "- **Parametric EQ stages can now be linear or minimum phase.**" CHANGELOG.md` prints 1. Today it prints 0.
  - The line sits between `### Added` and `### Changed` of `## [Unreleased]`, and `git diff -U0 HEAD~1 -- CHANGELOG.md` adds only that line.
  - `scripts/gate.sh .venv/bin/python scripts/gates/check_changelog.py CHANGELOG.md` exits 0 (the line passes it on a scratch copy today), and `scripts/gate.sh make check` prints `exit=0`. `.venv/bin/triviajudge-changelog` runs at commit and does not flag the line.

  Testing scope: this task changes only copy, and the changelog checks gate it. It needs no test.

## Notes

- **Owner ruling (D-10), recorded 2026-12-08 at /cad-plan:** the existing control-count pins are illegal. They pin how many controls the editor renders, which is a decision, not a bug (`docs/testing.md` rule 11). They are NOT bumped to new counts. Count pins of this shape are reshaped into the behavior they serve or deleted (rules 11 and 12), and the test writer picks the shape and values (CLAUDE.md: "A plan names the behavior, not the test"). Same-cause scope (`~/dev/CLAUDE.md` 10.2): the four `argCount(...)` count pins in `tests/js/components/matrix/matrixstageeditor.test.js` (:74, :92, :96, :108), and the 10 `controls: N` exact-count preconditions passed to `wheelOverEverything` in `tests/js/components/chrome/wheelbinding.test.js` (helper at :108-123), whose real job is keeping the wheel tests from passing vacuously (rule 10).
- The ruling counts ten `controls: N` sites, the numeric literals. Four more call sites pass `MATRIX_CONTROLS` and `CROSSFEED_CONTROLS` into the same comparison in the helper; Task 1 reshapes that one comparison, which covers all fourteen. The `values` exact count the same helper checks two lines below (six call sites) is the same pin on readable values; it is in scope under `~/dev/CLAUDE.md` 10.2 and Task 1 reshapes it with the `controls` comparison.
- **Owner-approved changelog line, recorded 2026-12-08 at /cad-plan, verbatim under `### Added`:** `- **Parametric EQ stages can now be linear or minimum phase.**`
- This plan departs from `references/plan-graph.md`'s "pin edits go in one last plan" ordering inside the plan: the pin reshape (Task 1) precedes the select (Task 2), because a select added first would leave its commit with a red `make check`, and `CLAUDE.md` forbids committing a failing gate. The plan itself is still the last plan, holding every pin edit and the changelog entry, and names every earlier plan in `depends_on`.
- This checkout has no container (`CLAUDE.local.md`), so the owner's browser correction of the select's words (D-02) happens on the `v2` port, not here.
