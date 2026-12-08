---
phase: 5
plan: 2
depends_on: [1]
requirements: []
files:
  - /home/atom/dev/eqlab/core/matrixspec.js
  - /home/atom/dev/eqlab/tests/matrixspec.test.js
  - /home/atom/dev/eqlab/tests/eqlab-chain.test.js
---

# Phase 5: EQ sections keep their phase choice - Plan 2: editing a section in eqlab keeps its phase argument

## Goal

A parametric EQ section carrying HQPlayer 6.3's per-section phase argument keeps it through HQPTuner. This plan makes every edit that rebuilds a stage through eqlab's `editedStage` keep the section's `p`.

## Must be true when done

- Editing another argument of a section carrying `p=l` or `p=m` leaves the rebuilt section text carrying the same `p` value.
- Switching such a section's type leaves the rebuilt text carrying the same `p` value.
- An EQ Assistant amend of such a section leaves its text carrying the same `p` value.
- In the rebuilt text `p` sits after `g` and before the biquad coefficients, so the same arguments always serialize the same way.
- Sections without `p` rebuild exactly as before: eqlab's existing tests pass unedited.

## Context

- D-07: `editedStage` keeps `p` at a fixed place in its canonical order, after `g` and before `b0`, so the search cache key in `src/search/search.js` (`JSON.stringify([s.kind, s.args])`, which relies on `editedStage`'s fixed order) stays stable.
- D-08: one fix covers three callers, the stage editor's field edits and type switch (hqptuner `StageEditor.js` `commit`, which calls `editedStage(base, patch)`) and the EQ Assistant amend (`amendOne` in `src/chain.js`). hqptuner's BandStrip slider path already keeps `p` and is not touched.
- D-01: the commit lands in `/home/atom/dev/eqlab` on `master`, on top of Plan 1's commit, not pushed. Nothing changes in the hqptuner tree.
- Commit by hand in the eqlab repository. Every file this plan declares lives in `/home/atom/dev/eqlab`, a separate git repository from hqptuner, so the commit is made there with `git -C /home/atom/dev/eqlab`, by hand, and this plan makes no hqptuner commit. Cadence's `lease-check` reads `git diff --cached` of the repository it runs in: run from hqptuner it sees an empty staged set and passes without seeing the eqlab paths, so it neither leases nor refuses them. The executor checks the eqlab commit by hand instead (Verify: `git -C /home/atom/dev/eqlab diff --stat HEAD~1` lists only the declared paths). Plan 3's submodule gitlink is the hqptuner-side record of this work.
- Out of scope: unknown arguments other than `p`, which editing still drops; code that generates stages (`newStage`, `bandToStage`, importers, compilers).

## Tasks

### Task 1: editedStage keeps p in its canonical order on every edit path

- **Files:** /home/atom/dev/eqlab/core/matrixspec.js, /home/atom/dev/eqlab/tests/matrixspec.test.js, /home/atom/dev/eqlab/tests/eqlab-chain.test.js
- **Reads:** /home/atom/dev/eqlab/core/matrixspec.js#editedStage, /home/atom/dev/eqlab/src/chain.js#amendOne, /home/atom/dev/eqlab/src/search/search.js#makeMeasurer, /home/atom/dev/eqlab/tests/matrixspec.test.js#test_edited_iir_arguments_serialize_in_canonical_order, /home/atom/dev/eqlab/tests/eqlab-chain.test.js#AMENDED
- **Decisions:** D-01, D-07, D-08, D-09, D-10
- **Pins:** /home/atom/dev/eqlab/tests/matrixspec.test.js, /home/atom/dev/eqlab/tests/eqlab-chain.test.js
- **Action:** Work in `/home/atom/dev/eqlab` on `master`, on top of Plan 1's commit. Write the tests first and run them red against the unchanged `editedStage`; the red must be an assertion failure.

  Behaviors the owner wants, one result each (D-09): editing another argument of a `p` section keeps `p`; switching the section's type keeps `p`; an EQ Assistant amend keeps `p`. The first two are both `editedStage` calls with a patch (hqptuner's stage editor passes `{ [arg]: value }` for a field and `{ type }` for a type switch); the third goes through `applyChanges` with an `amend` change. All three share one cause and are fixed in this one pass (`~/dev/CLAUDE.md` 10.2). Unit, lane and values are the test writer's; the existing `editedStage` and amend tests show the lanes these paths are already observed at. The fixed position of `p` (after `g`, before `b0`) is part of the behavior: a test may pin that the same arguments in any input order rebuild to one text. Sections without `p` are pinned by existing tests; add none for them and edit none (D-10).

  Then add `p` to the iir order list inside `editedStage` immediately after `g` and before `b0`. Change nothing else in that function: the delay and riaa orders, the empty-value deletion (which is what lets a `{ p: "" }` patch remove `p`, the path Plan 4's `none` option relies on) and the conv branch stay as they are.

  Run eqlab's whole suite green, run `filepawl check`, and commit only these three paths on eqlab `master`. Do not push.
- **Verify:**
  - `node --input-type=module -e 'import {parseProcess, editedStage} from "/home/atom/dev/eqlab/core/matrixspec.js"; const s = parseProcess("iir:type=peak;p=l;f=1000;q=1;g=-3")[0]; console.log(editedStage(s, {f: "2000"}).raw, editedStage(s, {type: "lshelf"}).raw)'` prints `iir:type=peak;f=2000;q=1;g=-3;p=l iir:type=lshelf;f=1000;q=1;g=-3;p=l`. At Plan 1's commit it prints both without `p=l`.
  - `node --input-type=module -e 'import {applyChanges} from "/home/atom/dev/eqlab/src/chain.js"; import {parseProcess} from "/home/atom/dev/eqlab/core/matrixspec.js"; console.log(applyChanges(parseProcess("iir:type=peak;f=1000;q=1;g=-3;p=m"), {amend: [{select: 1000, g: 2}]}).stages[0].raw)'` prints a section text ending in `;p=m`. At Plan 1's commit it prints `iir:type=peak;f=1000;q=1;g=2`.
  - `cd /home/atom/dev/eqlab && /home/atom/dev/hqptuner/scripts/gate.sh npm test` exits 0; `git -C /home/atom/dev/eqlab diff HEAD~1 -- tests/` shows only added lines.
  - Bite: with `core/matrixspec.js` restored to Plan 1's commit and the new tests kept, every new test fails on an assertion.
  - `git -C /home/atom/dev/eqlab status --short` is empty, `git -C /home/atom/dev/eqlab log --oneline -3` shows this commit above Plan 1's, above `863e229`, and `git -C /home/atom/dev/eqlab diff --stat HEAD~1` lists only the three declared paths; `git -C /home/atom/dev/hqptuner status --short` shows no path this plan wrote.

  Testing scope: outcomes are "field edit keeps p", "type switch keeps p", "amend keeps p". None is covered today; the canonical-order test exists for arguments without `p`. Smallest addition: one check per path at the lowest lane (`editedStage` for the first two, `applyChanges` amend for the third), using `p=l` or `p=m`. Sufficient evidence is the red-then-green run plus the suite green. Testing stops there: the stage editor's own wiring to `editedStage` is existing code pinned by `stageeditor-kind-remove.test.js` and is not re-tested.
