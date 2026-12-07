---
phase: 4
plan: 5
depends_on: [1, 2, 3, 4]
requirements: []
files:
  - CHANGELOG.md
---

# Phase 4: HF filters from HQPlayer 6.3 - Plan 5: The changelog line

## Goal

On HQPlayer 6.3.0 the HF filter choices work with the engine's new filter list, and each new filter shows in words. The release notes say so in the owner's words.

## Must be true when done

- `CHANGELOG.md` `[Unreleased]` `### Added` holds the D-10 line verbatim, and this phase adds no other changelog line.

## Context

- Locked: D-10 (the only entry, verbatim, under `[Unreleased]` `### Added`).
- `[Unreleased]` currently has `### Changed` and `### Fixed` but no `### Added`. Style is gated by `scripts/gates/check_changelog.py`, and `CONTRIBUTING.md` holds the spec. Load the `copy-rules` skill before touching `CHANGELOG.md`.
- Last plan: it runs after every plan whose change the line describes.

## Tasks

### Task 1: The changelog names 6.3's new HF filters

- **Files:** CHANGELOG.md
- **Reads:** CHANGELOG.md#[Unreleased], CONTRIBUTING.md, scripts/gates/check_changelog.py
- **Decisions:** D-10
- **Action:** Load `copy-rules`. Write the Markdown with Edit, never the shell. Under `## [Unreleased]`, add a `### Added` section where `CONTRIBUTING.md` and the gate place it among the existing `### Changed` and `### Fixed`; Keep a Changelog order puts Added first. It holds exactly this line, character for character: `- **Support for HQPlayer 6.3's new high-frequency filters**, 18k in linear and minimum phase and 20k in minimum phase.` Add no other line for this phase, and change no existing line.
- **Verify:**
  - `grep -cxF -- "- **Support for HQPlayer 6.3's new high-frequency filters**, 18k in linear and minimum phase and 20k in minimum phase." CHANGELOG.md` prints 1. Today it prints 0.
  - `git diff -U0 CHANGELOG.md` adds only that line and the `### Added` heading, with its blank separator lines.
  - `scripts/gate.sh .venv/bin/python scripts/gates/check_changelog.py` exits 0, and `scripts/gate.sh make check` is green. `.venv/bin/triviajudge-changelog` runs at commit and does not flag the line.

  Testing scope: copy only, gated by the changelog checks. No test.
