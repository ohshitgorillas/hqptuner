---
phase: 5
status: complete
completed: 2026-12-09
---

# Phase 5: EQ sections keep their phase choice - Summary

A parametric EQ section carrying HQPlayer 6.3's per-section phase argument `p=l` or `p=m` now passes eqlab's validation, keeps `p` through every edit, raises no issue in the matrix tab, and can be set, changed and cleared from the IIR stage editor.

## What shipped

- eqlab's `validateStage` accepts `p=l` and `p=m` on every IIR type and flags any other `p` value with `p must be l (linear) or m (minimum)` - `/home/atom/dev/eqlab/core/matrixspec.js` (eqlab `8fa51c8`)
- eqlab's `editedStage` keeps `p` in canonical order, after `g`, on a field edit, a type switch and an amend - `/home/atom/dev/eqlab/core/matrixspec.js` (eqlab `93adab8`)
- HQPTuner's vendored eqlab moved from `4e24b8d` to `93adab8`, so the matrix tab shows no issue for a `p=l` or `p=m` section - `hqptuner/static/vendor/eqlab`
- A `p` select in the IIR stage editor that sets, changes and clears the section's phase - `hqptuner/static/components/matrix/StageEditor.js`
- Stage editor and wheel tests no longer pin control counts - `tests/js/components/matrix/matrixstageeditor.test.js`, `tests/js/components/chrome/wheelbinding.test.js`
- The owner-approved changelog line under `[Unreleased]` `### Added` - `CHANGELOG.md`

## Commits

| Plan | Task | Commit | Description |
|---|---|---|---|
| 1 | 1 | eqlab 8fa51c8 | validateStage accepts p=l and p=m on every IIR type and flags any other p value |
| 2 | 1 | eqlab 93adab8 | editedStage keeps p in its canonical order on every edit path |
| 3 | 1 | 7cc548fb | bump the eqlab submodule to 93adab8; chip and stage-editor tests for p=l and p=m |
| 4 | 1 | 28bc4ff6 | stage editor and wheel suites stop pinning control counts |
| 4 | 2 | 4b1c5aee | IIR stage editor offers a p select that sets, changes and clears p |
| 4 | 3 | b3afe624 | changelog announces linear or minimum phase EQ stages |

The eqlab commits, with `fadc6a9` and `863e229` beneath them, were pushed to eqlab's `origin/master` on the owner's word during this run (`4e24b8d..93adab8`), which settled plan 3's blocking `risk_surface` finding as an owner override.

## Deviations

- [deviation] Plan 4 task 1 said to change no comment beyond the wheelbinding head and helper comments. The `MATRIX_CONTROLS` and `CROSSFEED_CONTROLS` constants became unused and were deleted, and the matrix fixture comment's clause saying its counts were "stated so a shrunken render fails the case" was dropped because it was no longer true. The crossfeed comment was left alone. Commit `28bc4ff6`.

## Open items

- `test_an_iir_argument_input_carries_the_stage_value` in `tests/js/components/matrix/matrixstageeditor.test.js` is now constrained by the reshaped peak test, a `docs/testing.md` rule 12 deletion candidate; left in place as outside plan 4's named pins.
- eqlab's `editedStage` docstring order summary "(type, f, q/bw/s, g / coefficients)" does not mention `p`; left unchanged because plan 2 said to change nothing else in the function.
- eqlab has no lint or typecheck command, so none ran through Cadence for plans 1 and 2; a manual strict `tsc --checkJs` on `core/matrixspec.js` passed. hqptuner's lease check cannot see eqlab commits, so plans 1 and 2 were checked by hand with `git diff --stat HEAD~1`.
- GitHub reports eqlab moved to `git@github.com:ohshitgorillas/EQLab.git`; the old lowercase URL in `.gitmodules` still redirects.
- The new `p` select has not been seen in a browser: this checkout has no container, so work here ends at `make check`.
- Plan 1's executor bracket was closed before its usage arrived, so its tokens and turns read as unrecorded.

## Goal check

The commits deliver the goal. eqlab now accepts the phase argument: the plan's one-liner against `/home/atom/dev/eqlab/core/matrixspec.js` printed `[0,0,1,1]` after `8fa51c8`, so `p=l` and `p=m` raise no issue and malformed `p` values still do. Edits keep it: the plan 2 one-liner printed `iir:type=peak;f=2000;q=1;g=-3;p=l iir:type=lshelf;f=1000;q=1;g=-3;p=l` after `93adab8`. HQPTuner takes that code: `git ls-tree HEAD hqptuner/static/vendor/eqlab` names `93adab8c72c19fb6ba8d5ca97e192e35363becf3`, equal to eqlab `master`. The stage editor exposes the choice: `hqptuner/static/components/matrix/StageEditor.js:168-170` renders a `p` select bound to `stageArgs(stage).p`. Plan 3 and plan 4 report `scripts/gate.sh make check` at `exit=0`, which I did not re-run. Nothing in the goal looks missing. The only unseen piece is the select's look, which this checkout cannot hand back.

complete locally, not CI-verified
