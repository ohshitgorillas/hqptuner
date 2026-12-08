---
phase: 5
plan: 1
requirements: []
files:
  - /home/atom/dev/eqlab/core/matrixspec.js
  - /home/atom/dev/eqlab/tests/matrixspec.test.js
---

# Phase 5: EQ sections keep their phase choice - Plan 1: eqlab's validation accepts the per-section phase argument

## Goal

A parametric EQ section carrying HQPlayer 6.3's per-section phase argument keeps it through HQPTuner. This plan makes eqlab's stage validation accept `p=l` and `p=m` on every IIR type and flag any other `p` value.

## Must be true when done

- In upstream eqlab (`/home/atom/dev/eqlab`, branch `master`), `validateStage` returns no issue for a section of any of the 11 IIR types, `biquad` included, that is otherwise valid and carries `p=l` or `p=m`.
- `validateStage` returns an issue for a section carrying `p` with any other value, `p=L`, `p=x` and a valueless `p` among them.
- Sections without `p` validate exactly as before: eqlab's existing tests pass unedited.
- The change is one commit on eqlab `master`, on top of `863e229`, not pushed.

## Context

- D-01: the fix lands in upstream `/home/atom/dev/eqlab` on `master`, never inside hqptuner's submodule checkout. This plan changes nothing in the hqptuner tree; its commit is made in `/home/atom/dev/eqlab`. Pushing eqlab is the owner's call alone.
- Commit by hand in the eqlab repository. Every file this plan declares lives in `/home/atom/dev/eqlab`, a separate git repository from hqptuner, so the commit is made there with `git -C /home/atom/dev/eqlab`, by hand, and this plan makes no hqptuner commit. Cadence's `lease-check` reads `git diff --cached` of the repository it runs in: run from hqptuner it sees an empty staged set and passes without seeing the eqlab paths, so it neither leases nor refuses them. The executor checks the eqlab commit by hand instead (Verify: `git -C /home/atom/dev/eqlab diff --stat HEAD~1` lists only the declared paths). Plan 3's submodule gitlink is the hqptuner-side record of this work.
- D-04: `p` is valid on all 11 IIR types. D-05: any value other than lowercase `l` or `m` reports `p must be l (linear) or m (minimum)`, owner text verbatim, and `p` is exempt from the number check.
- D-06: the issue renders through `validateStage` everywhere (stage editor issue line, chip `bad` class, raw editor issue line); no renderer changes here.
- Testing: hqptuner's `docs/testing.md` binds the tests written here too (tests-first, red bite run, one assertion per test, issue text is copy and never asserted). eqlab's suite runs with `npm test` (`node --test tests/*.test.js`) in `/home/atom/dev/eqlab`.

## Tasks

### Task 1: validateStage accepts p=l and p=m on every IIR type and flags any other p value

- **Files:** /home/atom/dev/eqlab/core/matrixspec.js, /home/atom/dev/eqlab/tests/matrixspec.test.js
- **Reads:** /home/atom/dev/eqlab/core/matrixspec.js#iirArgIssues, /home/atom/dev/eqlab/core/matrixspec.js#IIR_TYPES, /home/atom/dev/eqlab/core/matrixspec.js#riaaIssues, /home/atom/dev/eqlab/tests/matrixspec.test.js#issues
- **Decisions:** D-01, D-04, D-05, D-06, D-09, D-10
- **Pins:** /home/atom/dev/eqlab/tests/matrixspec.test.js
- **Action:** Work in `/home/atom/dev/eqlab` on `master` at `863e229`. Write the tests first and run them red against the unchanged `core/matrixspec.js`; the red must be an assertion failure, not an import error.

  Behaviors the owner wants, one result each (D-09): a section of any IIR type carrying `p=l` or `p=m` is not reported as having an issue; a section carrying any other `p` value is reported as having one. The unit, the assertion, the values and how the 11 types are swept are the test writer's (hqptuner `docs/testing.md` rules 2, 15, 17). The issue's wording is copy and is never asserted (rule 9); a test may count issues or compare against a clean stage. Sections without `p` are already pinned by the existing tests; add none for them and edit none (D-10).

  Then change `iirArgIssues` in `core/matrixspec.js` so `p` is a known argument on every IIR type, exempt from the `NUM` check, valid only when its value is exactly `l` or `m` (case-sensitive, manual §7.3: "Syntax is case sensitive!"), and otherwise yielding exactly the issue text `p must be l (linear) or m (minimum)`, character for character, the way `riaaIssues` yields `subsonic must be 0 or 1`. Do not add `p` to any entry of `IIR_TYPES`: an entry's `args` means required and its `oneOf` means one of a group, and hqptuner's `IirEditor` renders one text input per listed name, so listing `p` there would make it required, break the one-of check, and put a free-text field in the stage editor where D-02 wants a select. Keep the JSDoc types complete: hqptuner's strict `tsc --checkJs` checks this file through its imports once the submodule is bumped.

  Run eqlab's whole suite green, run `filepawl check` in `/home/atom/dev/eqlab` (the file sits under its 400-line watch line today; run `filepawl accept` if filepawl prints it), and commit only these two paths on eqlab `master` with a message stating the behavior and citing manual §7.3 p. 50. Do not push.
- **Verify:**
  - `node --input-type=module -e 'import {parseProcess, validateStage} from "/home/atom/dev/eqlab/core/matrixspec.js"; console.log(JSON.stringify(["iir:type=biquad;b0=1;b1=0;b2=0;a0=1;a1=0;a2=0;p=l","iir:type=peak;f=1000;q=1;g=-3;p=m","iir:type=peak;f=1000;q=1;g=-3;p=L","iir:type=peak;f=1000;q=1;g=-3;p"].map(s => validateStage(parseProcess(s)[0]).length)))'` prints `[0,0,1,1]`. At `863e229` it prints `[1,1,1,1]`.
  - The `p=L` case's single issue reads exactly `p must be l (linear) or m (minimum)` (print it with the same one-liner); this is a read of the approved copy, not a test assertion.
  - `cd /home/atom/dev/eqlab && /home/atom/dev/hqptuner/scripts/gate.sh npm test` exits 0, with every pre-existing test in `tests/matrixspec.test.js` unedited (`git -C /home/atom/dev/eqlab diff 863e229 -- tests/matrixspec.test.js` shows only added lines).
  - Bite: with `core/matrixspec.js` restored to `863e229` and the new tests kept, the new accept-side tests fail on an assertion.
  - `git -C /home/atom/dev/eqlab log --oneline -1` shows the new commit on `master`, parent `863e229`; `git -C /home/atom/dev/eqlab diff --stat HEAD~1` lists only `core/matrixspec.js` and `tests/matrixspec.test.js`; `git -C /home/atom/dev/eqlab status --short` is empty; `git -C /home/atom/dev/hqptuner status --short` shows no path this plan wrote.

  Testing scope: outcomes are "p=l/p=m clean on every IIR type" and "any other p value flagged". Nothing covers either today. Smallest addition: validation tests at `validateStage`, the lowest lane, sweeping the 11 types for the accept side and a few representative bad values (wrong case, unknown letter, valueless). Sufficient evidence is the red-then-green run plus the suite green; testing stops there. Rendering of the issue is hqptuner's and is checked in Plan 3. Effort: no fixtures beyond chain strings.
