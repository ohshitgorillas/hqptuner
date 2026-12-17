PLAN COMPLETE

Plan: .planning/phases/5/PLAN-4.md

Tasks: 3 of 3

| Task | Commit | Note |
|---|---|---|
| 1 - stage editor and wheel suites stop pinning control counts | 28bc4ff6 | Four argCount pins reshaped (peak and delay show every argument, lp1 shows f only, unknown type shows none) using distinct fixture values read back from inputs. wheelOverEverything now throws on zero drivable controls and, with `comparesValues`, on zero readable values; exact `controls`/`values` dropped, none bumped. Probe 1 (extra select in IirEditor): HEAD tests red on peak, lp1, unknown argCount and the stage-editor wheel case; reshaped tests exit=0. Probe 2 (no select in StageEditor): both stage-editor wheel cases fail with `no control a wheel could move: []`. Mutations, each red on its test: peak drops oneOf args; lp1 gets peak's args; unknown fallback gets f; delay drops its first arg; type picker loses wheelGuard. No test deleted. Rule 8 characterization exemption applies. make check exit=0. |
| 2 - IIR stage editor offers a p select that sets, changes and clears p | 4b1c5aee | Tests first in stageeditor-phase.test.js (set, change, clear via the select's onChange, found by wire option value `l`). All 3 failed against IirEditor with no select (null stub, new surface: `no phase select rendered`). Select rendered only when the type is an own key of IIR_TYPES (Object.hasOwn), after the schema inputs. Removing its onWheel turned test_a_wheel_over_the_stage_kind_and_type_pickers_replaces_no_stage red. matrixstageeditor.test.js untouched, and the wheelbinding diff is comment lines only. jscpd did not flag it. make check exit=0. |
| 3 - changelog announces linear or minimum phase EQ stages | b3afe624 | Owner line added verbatim as the last `### Added` item under `[Unreleased]`; grep -cxF prints 1; diff adds only that line; check_changelog.py exit=0; make check exit=0; pre-commit (triviajudge-changelog included) passed. |

Deviations: [deviation] Task 1 said to change no comment beyond the wheelbinding head and helper comments. The MATRIX_CONTROLS and CROSSFEED_CONTROLS constants became unused and were deleted. The matrix fixture comment above them said its counts were "stated so a shrunken render fails the case", which is no longer true, so that clause was dropped and the rest kept. The crossfeed comment is still true and was left alone.

Open items: test_an_iir_argument_input_carries_the_stage_value (matrixstageeditor.test.js) is now constrained by the reshaped peak test (rule 12 candidate for deletion); left in place as outside the plan's named pins. Full suite run: `make test test-js` (workflow.test_command is null), exit=0. Gate runs held several cores for about a minute each (four make check runs plus the suite); no process left behind.
