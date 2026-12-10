---
phase: 6
status: complete
completed: 2026-12-09
---

# Phase 6: IIR to FIR ringing limit survives - Summary

HQPTuner reads, writes and clears HQPlayer 6.3's `ringlimit` on the live `<matrix>` as the `matrix_ringlimit` field, shows it as "Max pre-ringing" in the matrix General card, and tests prove every other matrix write leaves it as it was.

## What shipped

- `matrix_ringlimit` FIELD_MAP entry reading and writing `ringlimit` on the live matrix - `hqptuner/conf/presetconf.py:149`
- Clearing the field removes `ringlimit` instead of writing it empty - `_clear_ringlimit`, `hqptuner/conf/presetconf.py:213`, routed at `:222`
- Fake daemon carries `ringlimit` on its matrix - `tests/support/fake_config_xml.py`
- Live form canary knows the `ringlimit` form field - `tests/live/test_live_forms.py`
- "Max pre-ringing" label and manual tooltip prose - `hqptuner/data/settings.json`
- `matrix_ringlimit` Matrix control read from the config file - `hqptuner/static/store/schema/postprocess.js:301`
- The control sits in the General card after IIR to FIR - `hqptuner/static/components/matrix/Tab.js:49`
- Survival tests: matrix setting change, pipeline edit, post-processing edit and profile materialize each keep `ringlimit` - `tests/matrix/test_ringlimit_survival.py`
- Matrix spec `ringlimit` row - `docs/matrix-spec.md`
- Changelog line under `[Unreleased]` `### Added` - `CHANGELOG.md`
- `hqptuner/conf/presetconf.py` filepawl allowance raised 421 to 433 by hand, owner-approved for this site - `.filepawl.toml`

## Commits

| Plan | Task | Commit | Description |
|---|---|---|---|
| 1 | 1 | 951a768c | fake daemon carries ringlimit on its live matrix |
| 1 | 2 | 9af58d8f | matrix_ringlimit reads and writes ringlimit on the live matrix; allowance 421 to 422 |
| 1 | 3 | 28834b91 | clearing matrix_ringlimit removes ringlimit from the live matrix; allowance 422 to 433 |
| 1 | 4 | 6da059a1 | live form canary knows the ringlimit form field |
| 2 | 1 | 4c10c12d | Max pre-ringing label and manual tooltip prose |
| 2 | 2 | 556d805e | matrix_ringlimit is a Matrix control read from the config file |
| 2 | 3 | 4358145a | Max pre-ringing sits in the General card after IIR to FIR |
| 3 | 1 | f33ebe5d | a matrix setting change leaves ringlimit as it was |
| 3 | 2 | b04c073f | a pipeline edit leaves ringlimit as it was |
| 3 | 3 | c15011cb | a post-processing edit leaves ringlimit as it was |
| 3 | 4 | ee4caa69 | materializing the running profile leaves ringlimit as it was |
| 3 | - | 82f53de4 | merge of branch cadence/phase-6-plan-3 |
| 4 | 1 | ec0c8867 | matrix spec documents the ringlimit attribute |
| 4 | 2 | 060a25e1 | changelog announces the Max pre-ringing control |

## Deviations

- [deviation] Plan 1 Task 2: `test_a_matrix_without_ringlimit_reads_back_without_one` passes against the pre-change code, since an unknown field is absent from `read_config` anyway; kept as a characterization test (9af58d8f).
- [deviation] Plan 1 Task 2: `filepawl accept` cannot raise an existing allowance, so the plan's growth of `hqptuner/conf/presetconf.py` blocked twice. The owner approved a hand edit of that one `.filepawl.toml` entry; `.filepawl.toml` was added to Plan 1's `files:` lease (9af58d8f, 28834b91).
- [deviation] Plan 4 Task 1: the `(6.3 form)` marker the Action named for the Wire field column was dropped, because the md-trivia pre-commit judge rejects it as a version stamp (ec0c8867). That judge was still wired on `dev` against the owner's order to disable it; it is now off (cdfbc447), and the row carries `(6.3 and later)` under a `## Wire truth` heading that names both forms (0d80d148).

## Open items

- The Max pre-ringing control has not been seen by the owner. v1 users see this tree, so the owner's visual check runs against v1 during `/cad-verify 6`; this checkout has no container, so v1 needs serving on a free port such as 8091.
- Plan 3 left two cases to a later writer change: a matrix starting as a self-closing `<matrix .../>` (`ensure_body`), and a matrix with no `<post_process>` chain (`ensure_plugin`).
- With the `phase_diff` gate off, the interaction of the parallel plans 2 and 3 went unreviewed.

## Goal check

The commits plausibly deliver the goal. The field is read and written on the live matrix (`hqptuner/conf/presetconf.py:149`, 9af58d8f), and clearing it drops the attribute rather than writing it empty (`presetconf.py:213-223`, 28834b91). The four survival tests (`tests/matrix/test_ringlimit_survival.py:41`, `:50`, `:60`, `:80`) each run with `ringlimit` both present and absent, covering a matrix setting change, a pipeline edit, a post-processing edit and a profile materialize. `scripts/gate.sh make check` printed `exit=0` after the wave 2 merge, and Plan 4's executor reports it at `exit=0` on the finished phase. Two gaps remain: the write paths that start from a self-closing matrix or a matrix without a post-processing chain have no survival test, and the UI control is unseen by the owner.

complete locally, not CI-verified
