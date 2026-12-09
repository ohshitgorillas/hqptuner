---
phase: 6
plan: 4
depends_on: [1, 2, 3]
requirements: []
files:
  - CHANGELOG.md
---

# Phase 6: IIR to FIR ringing limit survives - Plan 4: The changelog line

## Goal

The HQPlayer 6.3 matrix setting for the maximum pre-ringing time of IIR to FIR conversion is never lost to an HQPTuner write. This plan records the user-visible change, the new control, in the owner's words.

## Must be true when done

- `CHANGELOG.md` `[Unreleased]` `### Added` holds `- **The maximum pre-ringing of linear phase IIR to FIR conversion can now be set.**`, and this phase adds no other changelog line.
- `make check` is green on the finished phase.

## Context

- D-10: the only entry, under `[Unreleased]` `### Added`, verbatim: `- **The maximum pre-ringing of linear phase IIR to FIR conversion can now be set.**` It is owner-approved copy; load the `copy-rules` skill before touching `CHANGELOG.md`. The entry's style is gated by `scripts/gates/check_changelog.py` (spec in `CONTRIBUTING.md`) and judged by `triviajudge` at commit.
- This plan runs after Plans 1 to 3 because the changelog is the record every plan of the phase feeds, and it lands once the change it announces exists.

## Tasks

### Task 1: Announce the Max pre-ringing control in the changelog

- **Files:** CHANGELOG.md
- **Reads:** CONTRIBUTING.md, scripts/gates/check_changelog.py
- **Decisions:** D-10
- **Action:** Load the `copy-rules` skill first. Add the D-10 line, character for character, as the last item of the `### Added` list under `## [Unreleased]`, after `- **Parametric EQ stages can now be linear or minimum phase.**`: `- **The maximum pre-ringing of linear phase IIR to FIR conversion can now be set.**` Keep the file soft-wrapped (one list item per line). Touch no other line: no other entry for this phase, and no rewording of the neighbouring entries. A `CHANGELOG.md` edit runs its own gate only; the final `make check` below is the phase's AC6 check, not this edit's gate.
- **Verify:**
  - `cd /home/atom/dev/hqptuner && grep -cxF -- '- **The maximum pre-ringing of linear phase IIR to FIR conversion can now be set.**' CHANGELOG.md` prints `1`; before this task it prints `0`.
  - `perl -ne 'print if /^## \[Unreleased\]/../^## \[1\.20\.2\]/' CHANGELOG.md` shows the line inside `### Added`, after the parametric EQ line and before `### Changed`.
  - `git diff HEAD -- CHANGELOG.md` shows exactly one added line and no removed line.
  - `cd /home/atom/dev/hqptuner && scripts/gate.sh .venv/bin/python scripts/gates/check_changelog.py` exits 0.
  - `cd /home/atom/dev/hqptuner && scripts/gate.sh make check` exits 0 on the phase's finished tree (AC6).
  - Testing scope: the changelog is owner copy and carries no test; its proof is the exact-line check and the changelog gate.
