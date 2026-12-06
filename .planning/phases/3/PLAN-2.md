---
phase: 3
plan: 2
depends_on: [1]
requirements: []
files:
  - Dockerfile
  - tests/test_state_folder.py
  - tests/conftest.py
  - tests/api/test_connection.py
  - scripts/gates/testing/check_e2e_isolation.py
  - tests/gates/test_e2e_isolation.py
  - tests/e2e/support/stack.py
  - tests/e2e/test_abuse_bracket.py
  - scripts/abuse.sh
---

# Phase 3: One state folder setting - Plan 2: The nine variables leave the image and harnesses

## Goal

An appliance or packager points HQPTuner at one writable folder and every file HQPTuner writes lands there.

## Must be true when done

- The Dockerfile's only store setting is `HQPTUNER_STATE_DIR=/state`, and with the image's pins every store resolves to the same `/state/...` path the nine pins gave.
- No harness, image, script or doc sets one of the nine former per-store variables: `Dockerfile`, `tests/conftest.py`, `tests/e2e/support/stack.py`, `scripts/`, `README.md` and `docs/` name none of them. The named exceptions are the planning records, `gauntlet/specs/approved/` history, Plan 1's AC3 tests in `tests/test_state_folder.py` (which set them to prove they move nothing) and the literal Dockerfile fixtures in `tests/gates/test_container_env.py`.
- A full offline suite run writes nothing under the checkout's `state/`, and the e2e app writes only inside its own tmp folder.
- `scripts/gates/testing/check_e2e_isolation.py` still refuses a stack that leaves a written path unredirected, and passes a stack that redirects the folder alone.

## Context

- Locked: D-02 (image, conftest and e2e stack switch to the folder), D-06 (Dockerfile pins `HQPTUNER_STATE_DIR=/state` alone), D-07 (harnesses redirect the folder).
- Plan 1 left the nine per-store lines in the Dockerfile, `tests/conftest.py` and `tests/e2e/support/stack.py` beside the new `HQPTUNER_STATE_DIR`. HQPTuner no longer reads them, so each removal here moves no path.
- `check_e2e_isolation.py` derives each field's variable from its name (`env_name`). After Plan 1 the nine store fields read no variable, so the stack dropping their lines would turn the gate red. Task 3 reworks the gate before Task 4 drops them.

## Tasks

### Task 1: The image pins the folder alone

- **Files:** Dockerfile, tests/test_state_folder.py
- **Reads:** Dockerfile, scripts/gates/check_container_env.py#pinned, hqptuner/config.py#Config
- **Decisions:** D-06
- **Pins:** tests/gates/test_container_env.py
- **Action:** Remove the nine per-store pins (`HQPTUNER_BACKUP_DIR` through `HQPTUNER_CONNECTION_FILE`) from the Dockerfile's `ENV` block, leaving `HQPTUNER_STATE_DIR=/state`, `HQPTUNER_LISTEN_HOST` and `HQPTUNER_IN_IMAGE`. Rewrite the comment above `useradd`, which says `/state` holds "the two persistent dirs", so it says `/state` holds what HQPTuner saves, present tense and no history. Add a test (AC5): with the `HQPTUNER_*` values the Dockerfile's `ENV` block sets applied to the environment, every store resolves to the `/state/...` path the nine pins gave. Those are `/state/connection.json`, `/state/backups`, `/state/presets`, `/state/live-presets.json`, `/state/favorites.json`, `/state/narrowing.json`, `/state/descriptions.json`, `/state/matrixmodes.json` and `/state/autopilot.json`, written out in the test rather than derived from `Store.name`. The test reads the Dockerfile's `ENV` values itself. The gate module's `pinned` parser is one way, as `tests/gates/test_container_env.py` loads it.
- **Verify:** `grep -c 'HQPTUNER_.*_FILE\|HQPTUNER_BACKUP_DIR\|HQPTUNER_PRESET_DIR' Dockerfile` prints 0. Today it prints 9. `scripts/gate.sh .venv/bin/pytest tests/test_state_folder.py tests/gates/test_container_env.py -q` passes. Testing scope: the AC5 test is characterization, since the same paths resolve before and after this task. Say so in the hand-back. It is the check that catches an image losing its folder pin: with `HQPTUNER_STATE_DIR` deleted from a copy of the `ENV` block, every case goes red. Confirm that once by hand and do not commit it. `scripts/gate.sh make check` is green.

### Task 2: The conftest guard redirects the folder alone

- **Files:** tests/conftest.py, tests/api/test_connection.py
- **Reads:** tests/conftest.py#_state_never_touches_the_repo
- **Decisions:** D-02, D-07
- **Action:** Remove `_REPO_PATH_ENVS` and its nine variables. `_state_never_touches_the_repo` then sets only `HQPTUNER_STATE_DIR` to its session tmp directory. Rewrite the guard's docstring and the comment above the removed table so they describe the folder redirect, and drop the claim about `*_file` overrides. In `tests/api/test_connection.py`, rewrite the module docstring's sentence saying the guard "covers the stores it knows by name, not this one", which is false once the guard redirects the folder. Change no test body.
- **Verify:** `grep -c '_REPO_PATH_ENVS\|HQPTUNER_CONNECTION_FILE\|HQPTUNER_BACKUP_DIR' tests/conftest.py` prints 0. Today it prints more than 0. Then show the suite keeps out of the checkout:
  1. Create a marker file outside the repo.
  2. Run `scripts/gate.sh make check` and confirm it is green.
  3. Run `find state -newer <marker>` from the repo root. It lists nothing, or reports that `state` does not exist.

  No new test: the guard is fixture plumbing, and the find check is its evidence.

### Task 3: The e2e isolation gate covers the stores through the folder

- **Files:** scripts/gates/testing/check_e2e_isolation.py, tests/gates/test_e2e_isolation.py
- **Reads:** scripts/gates/testing/check_e2e_isolation.py#settings_path_fields, scripts/gates/testing/check_e2e_isolation.py#unredirected, scripts/gates/check_container_env.py#path_fields, scripts/gates/check_container_env.py#_suffix, hqptuner/config.py#Store
- **Decisions:** D-01, D-02
- **Action:** Today the gate takes each `Path` field's variable from the field name (`env_name`). It therefore demands `HQPTUNER_CONNECTION_FILE` and the other eight names, which Config no longer reads. Rework it so its rule becomes:
  - A `Path` field that reads a `HQPTUNER_*` variable must have that variable set in `_app_env`, or be in `EXEMPT`. Take the variable from the field's own reader, as `scripts/gates/check_container_env.py` `path_fields` does, not from the field name.
  - A `Path` field that reads no variable passes only if it is one of the stores `hqptuner/config.py` declares as a `Store`, since those resolve under `state_dir`. Any other such field is a failure line.
  - A stale `EXEMPT` entry still fails.
  - Keep reading `config.py` and `stack.py` as source, never importing the app. Give the checks seams that take source text, the way `check_container_env.py` does, so tests drive literal sources.
  - `EXEMPT` keeps `data_dir` only, and nothing is added to it.
  - Rewrite the module docstring to state the rule.

  Write the tests first in the new `tests/gates/test_e2e_isolation.py`, loading the gate the way `tests/gates/test_container_env.py` does. Behavior to pin:
  - A config whose stores read no variable, with a stack setting only `HQPTUNER_STATE_DIR`, passes.
  - A stack that leaves `HQPTUNER_STATE_DIR` unset fails.
  - A `Path` field that reads no variable and is not a store fails.
- **Verify:** `scripts/gate.sh .venv/bin/pytest tests/gates/test_e2e_isolation.py -q` passes. Testing scope:
  - The source-text seams are new, and the current gate has no entry that takes literal sources (`settings_path_fields()` reads the fixed `CONFIG` path; patching that global is barred by docs/testing.md rule 3). A red run against the reverted gate can only error, which rule 8 counts as no evidence. Discharge the bite statically, as rule 8 says, and state it in the hand-back. The null stub: the module present with the new seam functions named and signed as in the rework, each returning its zero value, an empty failure list. The two refusal cases (a stack leaving `HQPTUNER_STATE_DIR` unset; a non-store `Path` field that reads no variable) fail that stub by assertion.
  - The pass case (folder-only stack, stores reading no variable) passes the stub by construction, so it carries no bite of its own. Its end-to-end evidence is Task 4: `check_e2e_isolation.py` exits 0 on the stripped checkout, which the current gate would refuse for the nine missing lines. Name that in the hand-back.
  - Stop there.

  `.venv/bin/python scripts/gates/testing/check_e2e_isolation.py` exits 0 on the checkout, whose stack still carries the nine lines. `scripts/gate.sh make check` is green.

### Task 4: The e2e stack redirects the folder alone

- **Files:** tests/e2e/support/stack.py, tests/e2e/test_abuse_bracket.py, scripts/abuse.sh
- **Reads:** tests/e2e/support/stack.py#_app_env, tests/e2e/test_abuse_bracket.py, scripts/abuse.sh
- **Decisions:** D-02, D-07
- **Action:** Remove the nine per-store lines from `_app_env`, leaving `HQPTUNER_STATE_DIR` set to `tmp`. Rewrite the `_app_env` docstring paragraph that lists stores redirected one by one, so it says the folder holds every store. In `tests/e2e/test_abuse_bracket.py`, rewrite the module docstring bullet and the `STORES` comment that name "`Dockerfile`'s `HQPTUNER_*` path knobs" as the source of the store file names. Those knobs are gone: the names are each store's file name in the state folder. In `scripts/abuse.sh`, rewrite the comment above the store list that reads "HQPTuner's own stores, the seven user-owned paths Dockerfile's ENV block names." so it names the stores as files in the state folder, the same cause as the `test_abuse_bracket.py` comment (`~/dev/CLAUDE.md` 10.2). Change no test body or value and no line of `abuse.sh` but that comment.
- **Verify:**
  - `grep -c 'HQPTUNER_.*_FILE"\|HQPTUNER_BACKUP_DIR\|HQPTUNER_PRESET_DIR' tests/e2e/support/stack.py` prints 0. Today it prints 9.
  - `.venv/bin/python scripts/gates/testing/check_e2e_isolation.py` exits 0.
  - `grep -c "Dockerfile's ENV block" scripts/abuse.sh` prints 0. Today it prints 1.
  - `scripts/gate.sh make check` is green.
  - `scripts/gate.sh make test-e2e` is green, the CI required job `e2e`. It runs a headless browser and an app subprocess against in-process fakes and never touches hqplayerd. Name its CPU footprint to the user before running it (`~/dev/CLAUDE.md` 3.1). If the host cannot run it, record the run as skipped and leave it to the CI `e2e` job.
  - No new test: the gate and the e2e suite are the evidence.

## Notes

- Task 3 changes a gate's logic, and no decision names it. It is needed because D-02/D-07 have the stack switch to the folder, and the current gate would refuse a stack that no longer sets variables Config does not read. It adds no `EXEMPT` entry. It refuses at least everything it refused before for any `Path` field that reads a variable, and adds a refusal for a non-store `Path` field that reads none. The owner should still see it as a gate change.
