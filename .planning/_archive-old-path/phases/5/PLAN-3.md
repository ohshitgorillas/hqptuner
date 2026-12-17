---
phase: 5
plan: 3
depends_on: [1, 2]
requirements: []
files:
  - hqptuner/static/vendor/eqlab
  - tests/js/components/matrix/flowrow-phase.test.js
  - tests/js/components/matrix/matrixstageeditor.test.js
---

# Phase 5: EQ sections keep their phase choice - Plan 3: HQPTuner takes eqlab's phase fix

## Goal

A parametric EQ section carrying HQPlayer 6.3's per-section phase argument keeps it through HQPTuner. This plan bumps hqptuner's eqlab submodule to the eqlab `master` commit carrying Plans 1 and 2, so the matrix tab stops flagging such sections and stops dropping `p` on edit.

## Must be true when done

- hqptuner's eqlab submodule pointer names the head of eqlab `master` in `/home/atom/dev/eqlab`, the commit carrying Plans 1 and 2.
- In the Matrix tab, a section carrying `p=l` or `p=m` shows no issue in the stage editor and its chip is not marked `bad`.
- A section carrying any other `p` value shows an issue in the stage editor and its chip is marked `bad`. This already holds at `4e24b8d` (the section is flagged as "does not apply") and stays held by Plan 1's `validateStage` tests plus the unchanged wiring; this plan adds no test for it.
- Every existing hqptuner test passes unedited and `make check` is green.

## Context

- D-01: the bump is local only and also carries eqlab's two unpushed commits `fadc6a9` and `863e229`. The eqlab push is the owner's word alone and must precede any hqptuner ship: CI, the docker build and the release check the submodule out with `submodules: true` and cannot fetch an unpushed commit. This plan pushes nothing.
- D-06: the chip's `bad` class (`StageChip` in `FlowRow.js`), the stage editor's issue line (`StageEditor`) and the raw editor's issue line (`RawEditor` in `FlowRow.js`) all read `validateStage`; none of them changes. No existing test pins the chip's `bad` state.
- D-03: no Python change; the backend passes `process` through as an opaque string.
- This checkout has no container (`CLAUDE.local.md`): work ends at `make check`; no `/task-check`, no hand-back URL. Every gate run goes through `scripts/gate.sh`.

## Tasks

### Task 1: The matrix tab accepts p=l and p=m sections through the bumped eqlab

- **Files:** hqptuner/static/vendor/eqlab, tests/js/components/matrix/flowrow-phase.test.js, tests/js/components/matrix/matrixstageeditor.test.js
- **Reads:** hqptuner/static/components/matrix/FlowRow.js#StageChip, hqptuner/static/components/matrix/FlowRow.js#RawEditor, hqptuner/static/components/matrix/StageEditor.js#StageEditor, tests/js/components/matrix/flowrow-raw.test.js#handlerOf, tests/js/components/matrix/matrixstageeditor.test.js#editor
- **Decisions:** D-01, D-03, D-06, D-09, D-10
- **Pins:** tests/js/components/matrix/matrixstageeditor.test.js, tests/js/components/matrix/flowrow-raw.test.js, tests/js/components/matrix/stageeditor-kind-remove.test.js, tests/js/components/chrome/wheelbinding.test.js
- **Action:** Write the tests first, with the submodule still at `4e24b8d`, and run them red; the red must be an assertion failure.

  Behavior the owner wants, one result (D-09, AC1): in the Matrix tab, a section carrying `p=l` or `p=m` is not marked bad (its chip carries no `bad` class, and the stage editor docked on it shows no issue line). The lane, unit and values are the test writer's (`docs/testing.md` rules 15 and 17); the `bad` class and the `mtx-issues` class are state-bearing classes and may be asserted, the issue's words may not (rule 9). Rule 12 weighs how much of this a rendered test adds over Plan 1's `validateStage` tests: no existing test pins the chip's `bad` state, so the chip half of AC1 needs a check here; the 11-type sweep already lives in eqlab and is not repeated. Write no bad-`p` test at this lane: at `4e24b8d` such a section is already flagged ("does not apply"), so the test could not bite, and AC2 is held by Plan 1's `validateStage` tests plus the unchanged wiring. Put chip tests in the new `tests/js/components/matrix/flowrow-phase.test.js`; stage-editor issue-line tests, if any, go into `matrixstageeditor.test.js` as added tests. Edit no existing test (D-10).

  Then bump the submodule: fetch `master` from `/home/atom/dev/eqlab` into `hqptuner/static/vendor/eqlab`, check that commit out detached, and stage the gitlink with `git add hqptuner/static/vendor/eqlab`. Do not edit `.gitmodules`, do not edit any file inside the submodule, and do not push anything. The bump brings in eqlab's root `pyproject.toml`, `.filepawl.toml` and `.gitignore` and a changed `.claude/settings.json`; if any hqptuner gate reacts to those, that is a finding for the owner (a 6.1 question quoting the failing line), never an exemption.

  Run `scripts/gate.sh make check` green, then commit the gitlink and the test files together, with a message naming the eqlab commits the bump carries and stating that eqlab `master` must be pushed before any hqptuner ship.
- **Verify:**
  - `git ls-tree HEAD hqptuner/static/vendor/eqlab | awk '{print $3}'` equals `git -C /home/atom/dev/eqlab rev-parse master`; today it prints `4e24b8d9167e08d225f91c719c102b9e0d3a98c2`.
  - `node --input-type=module -e 'import {parseProcess, validateStage} from "/home/atom/dev/hqptuner/hqptuner/static/vendor/eqlab/core/matrixspec.js"; console.log(validateStage(parseProcess("iir:type=peak;f=1000;q=1;g=-3;p=l")[0]).length)'` prints `0`; today it prints `1`.
  - The new chip test(s) were red at `4e24b8d` on an assertion and are green after the bump.
  - `scripts/gate.sh make check` prints `exit=0`.
  - `git diff HEAD~1 -- tests/js/components/matrix/matrixstageeditor.test.js` shows only added lines; `git diff HEAD~1 --stat` lists only the gitlink and the declared test files.

  Testing scope: outcomes are "a p=l/p=m chip is not bad" and "the docked editor shows no issue for it". "A bad p is still flagged" is already true before this plan and is held by Plan 1's tests, so it gets no check here. Plan 1 covers the validation itself; the issue line's wiring to `validateStage` is pinned by `test_a_missing_required_argument_is_reported` and `test_a_valid_stage_shows_no_issue_line`; the chip's wiring is pinned by nothing. Smallest addition: one chip check for a `p` section not marked bad, plus whatever stage-editor check the writer judges not redundant. Sufficient evidence is red-then-green plus `make check` green. Testing stops there; no type sweep at this lane. Effort: the `renderTree` seam `flowrow-raw.test.js` already uses.
