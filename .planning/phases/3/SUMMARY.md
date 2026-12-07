---
phase: 3
status: complete
completed: 2026-12-07
---

# Phase 3: One state folder setting - Summary

`HQPTUNER_STATE_DIR` names one writable folder that holds every store and `login-secret.key`, and it replaces the nine per-store variables in the code, the image, the test harnesses and the docs.

## What shipped

- `Config.state_dir`, read from `HQPTUNER_STATE_DIR`, resolves every store flat under one folder; unset or empty falls back to `state/` beside the package in a checkout and the per-user data directory in a frozen build - `hqptuner/config.py`
- The container gate accepts a pin of exactly `/state` - `scripts/gates/check_container_env.py`
- The image pins `HQPTUNER_STATE_DIR=/state` alone - `Dockerfile`
- The conftest guard and the e2e stack redirect the folder alone - `tests/conftest.py`, `tests/e2e/support/stack.py`
- The e2e isolation gate takes each `Path` field's variable from its reader and passes variable-less fields only as declared stores - `scripts/gates/testing/check_e2e_isolation.py`, `tests/gates/test_e2e_isolation.py`
- README configuration row and changelog entry - `README.md:285`, `CHANGELOG.md:9`
- Architecture §5.6 states the folder rule; the matrix spec no longer names the removed variables - `docs/architecture.md`, `docs/matrix-spec.md`

## Commits

| Plan | Task | Commit | Description |
|---|---|---|---|
| 1 | 1 | 66364b80 | Container gate accepts a pin of exactly `/state` |
| 1 | 2 | 0f8b7f51 | Image and test harnesses name a state folder |
| 1 | 3 | 1aa8378f | Every store resolves under one state folder; README row and changelog entry |
| 2 | 1 | ec92c1d4 | The image pins the state folder alone |
| 2 | 2 | 50b991c1 | The conftest guard redirects the state folder alone |
| 2 | 3 | 054d51b6 | The e2e isolation gate covers the stores through the folder |
| 2 | 4 | cfd70e0b | The e2e stack redirects the state folder alone |
| 3 | 1 | 2eb78a29 | Architecture §5.6 states the one state folder rule |
| 3 | 2 | ebcf530a | The matrix spec stops naming the removed store variables |

## Deviations

- [deviation] Plan 1 Task 3: D-10's locked changelog line was refused by the pre-commit `changelog-trivia` judge (`CHANGELOG.md:9: states what code did in earlier release (defining each file individually)`). The owner approved the replacement `- **HQPTuner's state folder location can now be defined** through an environment variable.`, which shipped verbatim in 1aa8378f.

## Open items

- `tests/api/test_connection_lane.py`'s module docstring still says the conftest guard "covers the stores it knows by name", which has been false since 50b991c1. It has the same cause as the `tests/api/test_connection.py` docstring Plan 2 fixed, but the file was outside Plan 2's lease.
- ROADMAP Phase 3 success criteria 2 ("A per-store variable that is set still wins over the folder") and 3 ("With the new setting unset, every store defaults where it does today") no longer describe the phase. The owner rulings D-02 (per-store variables removed) and D-03 (a checkout's `backups/` and `presets/` move under `state/`) replaced them.
- The Plan 1 risk-surface review's one medium finding was declined by the owner and is recorded in `.planning/records/DECLINED.md`: `hqptuner/config.py:241` compares against `_UNSET_PATH = Path()`, so `HQPTUNER_STATE_DIR=.` reads as unset.
- The trace close for Plan 1's first executor dispatch carries no token, turn or duration figures, because it was written before they arrived.

## Goal check

The nine commits plausibly deliver the goal. The image's `ENV` block now holds only `HQPTUNER_STATE_DIR=/state`, `HQPTUNER_LISTEN_HOST` and `HQPTUNER_IN_IMAGE` (`Dockerfile:38-40`). Outside `.planning/`, the nine per-store variable names appear only in `tests/test_state_folder.py`, `tests/gates/test_container_env.py` and `gauntlet/specs/approved/` (repo-wide `grep -rl`), and these are the plan's named exceptions. Plan 1 reports the targeted suite at 83 passed, with the login test proving that `connection.json` and `login-secret.key` land in the folder (`tests/api/login/test_state_folder_login.py`, red against the base `config.py` by assertion). Plan 2 reports `make test-e2e` at 108 passed, and the reworked isolation gate exits 0 on the stripped stack. The README row is at `README.md:285` and the changelog entry is at `CHANGELOG.md:9`. Two ROADMAP criteria no longer match what shipped: criterion 2 (per-store overrides win) and criterion 3 (unset defaults unchanged) were superseded by the owner rulings D-02 and D-03, and `/cad-verify` should judge against those decisions rather than the roadmap text. The `HQPTUNER_STATE_DIR=.` edge case was declined, not fixed.

complete locally, not CI-verified
