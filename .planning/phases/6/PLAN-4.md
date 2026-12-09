---
phase: 6
plan: 4
depends_on: [1, 2, 3]
requirements: []
files:
  - docs/matrix-spec.md
  - CHANGELOG.md
---

# Phase 6: IIR to FIR ringing limit survives - Plan 4: The records, the matrix spec row and the changelog line

## Goal

The HQPlayer 6.3 matrix setting for the maximum pre-ringing time of IIR to FIR conversion is never lost to an HQPTuner write. This plan records the change: the matrix spec documents `ringlimit` (D-12), and the changelog announces the new control in the owner's words (D-10).

## Must be true when done

- `docs/matrix-spec.md`'s `<matrix>` attribute table, "Wire truth (live 6.0.4 form)", carries a `ringlimit` row with D-02's facts (AC8).
- `CHANGELOG.md` `[Unreleased]` `### Added` holds `- **The maximum pre-ringing of linear phase IIR to FIR conversion can now be set.**`, and this phase adds no other changelog line.
- `make check` is green on the finished phase.

## Context

- D-12: `docs/matrix-spec.md` gains a `ringlimit` row in its `<matrix>` attribute table, from D-02's facts. D-02: the setting is `ringlimit` on the live `<matrix>` element; HQPlayer 6.3's own form field is `<input type="number" id="ringlimit" name="ringlimit" min="-1" max="1000" step="0.001">` labeled "Max pre-ringing", with no unit; sources are readme §1.11 and manual §7 p. 46. The table's other rows read Control, Widget, Wire field, XML ground truth (readme §1.11).
- `docs/` is design record, not user-facing copy. Markdown is written with `Write`/`Edit`, never from the shell, soft-wrapped (`.claude/hooks/md-softwrap.py`), and every added markdown line is judged by `triviajudge-md` at commit, so the row states facts and carries no history of how they were found. A `docs/` edit runs its own gate only.
- D-10: the only changelog entry, under `[Unreleased]` `### Added`, verbatim: `- **The maximum pre-ringing of linear phase IIR to FIR conversion can now be set.**` It is owner-approved copy; load the `copy-rules` skill before touching `CHANGELOG.md`. The entry's style is gated by `scripts/gates/check_changelog.py` (spec in `CONTRIBUTING.md`) and judged by `triviajudge` at commit.
- This plan runs after Plans 1 to 3 because the spec row and the changelog are the records every plan of the phase feeds, and they land once the change they describe exists.

## Tasks

### Task 1: The matrix spec documents ringlimit

- **Files:** docs/matrix-spec.md
- **Reads:** docs/matrix-spec.md#Wire truth (live 6.0.4 form), .claude/hooks/md-softwrap.py
- **Decisions:** D-02, D-12
- **Action:** Add one row to the table under `## Wire truth (live 6.0.4 form)` in `docs/matrix-spec.md`, directly after the `| IIR to FIR | ...` row and before the `| Profile | ...` row, carrying D-02's facts in the table's four columns: Control `Max pre-ringing`; Widget a number from -1 to 1000 in steps of 0.001, no unit; Wire field `ringlimit`, marked as HQPlayer 6.3's form field since the heading names the 6.0.4 form; XML ground truth `<matrix ringlimit>`. The row reads, for example: `| Max pre-ringing | number, -1 to 1000, step 0.001, no unit | `ringlimit` (6.3 form) | `<matrix ringlimit>` |`. Facts only from D-02: no unit guess, no default value, no claim about what the engine does with the value, no em dash. Touch no other line of the file.
- **Verify:**
  - `cd /home/atom/dev/hqptuner && grep -c 'ringlimit' docs/matrix-spec.md` prints `1`; before this task it prints `0`.
  - `cd /home/atom/dev/hqptuner && perl -ne 'print if /^\| IIR to FIR/../^\| Profile/' docs/matrix-spec.md` prints three lines: the IIR to FIR row, the new `ringlimit` row naming `Max pre-ringing`, `-1`, `1000`, `0.001` and `<matrix ringlimit>`, then the Profile row.
  - `git diff HEAD -- docs/matrix-spec.md` shows exactly one added line and no removed line.
  - `cd /home/atom/dev/hqptuner && .venv/bin/python .claude/hooks/md-softwrap.py --check docs/matrix-spec.md` exits 0.
  - Testing scope: documentation carries no test; its proof is the row readback and the markdown gate.

### Task 2: Announce the Max pre-ringing control in the changelog

- **Files:** CHANGELOG.md
- **Reads:** CONTRIBUTING.md, scripts/gates/check_changelog.py
- **Decisions:** D-10
- **Action:** Load the `copy-rules` skill first. Add the D-10 line, character for character, as the last item of the `### Added` list under `## [Unreleased]`, after `- **Parametric EQ stages can now be linear or minimum phase.**`: `- **The maximum pre-ringing of linear phase IIR to FIR conversion can now be set.**` Keep the file soft-wrapped (one list item per line). Touch no other line: no other entry for this phase, and no rewording of the neighbouring entries. A `CHANGELOG.md` edit runs its own gate only; the final `make check` below is the phase's AC6 check, not this edit's gate.
- **Verify:**
  - `cd /home/atom/dev/hqptuner && grep -cxF -- '- **The maximum pre-ringing of linear phase IIR to FIR conversion can now be set.**' CHANGELOG.md` prints `1`; before this task it prints `0`.
  - `perl -ne 'print if /^## \[Unreleased\]/../^## \[1\.20\.2\]/' CHANGELOG.md` shows the line inside `### Added`, after the parametric EQ line and before `### Changed`.
  - `git diff HEAD -- CHANGELOG.md` shows exactly one added line and no removed line.
  - `cd /home/atom/dev/hqptuner && scripts/gate.sh .venv/bin/python scripts/gates/check_changelog.py` exits 0.
  - `cd /home/atom/dev/hqptuner && scripts/gate.sh make check` exits 0 on the phase's finished tree, and `git diff --diff-filter=M --name-only 9d3f03e7..HEAD -- tests/` prints exactly `tests/js/store/tabmap.test.js` and `tests/live/test_live_forms.py`, the two D-11 additions, plus the test support module `tests/support/fake_config_xml.py` that D-07 changes (AC6). Commit `9d3f03e7` is the phase's planning commit, before any implementation.
  - Testing scope: the changelog is owner copy and carries no test; its proof is the exact-line check and the changelog gate.
