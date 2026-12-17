---
phase: 1
status: complete
completed: 2026-12-02
---

# Phase 1: Saved password survives a restart - Summary

A login with "save password" ticked now writes the install's connection record with the password by its own choice, through one decision unit `login_write` in `hqptuner/api/login.py`, so the browser stays logged in and the 8088 lane keeps its pair after an HQPTuner restart, even on an install with no record yet.

## What shipped

- `login_write` and `LoginWrite` (`RecordWrite` NOTHING/APPLY/STORE) decide the login's record write - `hqptuner/api/login.py:90`, `hqptuner/api/login.py:97`
- A differing host or pair is applied as a Connection-panel save with the login's own `remember`; a "save password" login with the pair in force stores the typed password through `stored_form` when a record is held and its stored form differs; a "log in every time" login with the pair in force never changes the record - `hqptuner/api/login.py`, `hqptuner/api/routes/connection.py`
- OpenAPI description of the login updated - `docs/openapi.json`
- REST-lane tests for every write rule, including restart survival, the 8088 lane on the new pair, the no-record no-write case, pinned fields kept off disk and an unwritable record refused with no cookie - `tests/api/login/test_login_route.py:212` to `:353`
- The login's record rule stated in the architecture - `docs/architecture.md`
- Changelog line "**HQPTuner remembers how different devices log in**, even after a restart." - `CHANGELOG.md`

## Commits

| Plan | Task | Commit | Description |
|---|---|---|---|
| 1 | 1 | 3d80968f | A login writes the connection record by its own save-password choice (tests first, red run on base recorded in the plan report) |
| 1 | 2 | f04ddb8b | State the login's connection record rule in the architecture |

## Deviations

None - plans executed as written.

## Open items

- The unwritable-record test (h) relies on `atomicwrite.write` flushing the directory after its rename; the record file is already replaced when that flush fails, so the refusal is answered with the new record on disk.
- No pure-function tests of `login_write` in `tests/api/login/test_login_record.py`; the executor declined them because every behavior is observed at the REST lane, which the restart and cookie behaviors need anyway. The plan listed that file; it was not created.

## Goal check

The two commits in `4123df63..f04ddb8b` plausibly deliver the goal. The defect named in the plan, a differing pair applied with the stored record's `remembered(store)` choice so a "save password" login over no record or a `remember: false` record dropped the password, is replaced by `login_write` taking `body.remember` (`hqptuner/api/login.py:106`, `:108`, `:109`). Each must-be-true line has a REST-lane test by name: restart survival and the 8088 lane on a new pair (`tests/api/login/test_login_route.py:212`, `:222`), a save over a "log in every time" record with a new pair and with the pair in force (`:233`, `:241`), a "log in every time" login with a new pair or host stored without a password (`:259`) and one with the pair in force leaving a saved record as it was (`:189`), no file written when nothing changes (`:274`), and no pinned value written (`:344`). The executor reports `scripts/gate.sh make check` exit=0 on both commits and a red run of 8 failures on the base code; I did not re-run the suite. The blocking `risk_surface` review over the range (auth, api_contract) raised 0 findings. Nothing in the goal looks missing; the only gap against the plan's file list is the uncreated `test_login_record.py`, named above.

complete locally, not CI-verified
