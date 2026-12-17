---
phase: 3
plan: 1
requirements: []
files:
  - scripts/gates/check_container_env.py
  - tests/gates/test_container_env.py
  - Dockerfile
  - tests/conftest.py
  - tests/e2e/support/stack.py
  - hqptuner/config.py
  - tests/test_state_folder.py
  - tests/test_frozen_paths.py
  - tests/api/login/test_state_folder_login.py
  - README.md
  - CHANGELOG.md
---

# Phase 3: One state folder setting - Plan 1: The folder setting

## Goal

An appliance or packager points HQPTuner at one writable folder and every file HQPTuner writes lands there.

## Must be true when done

- Starting HQPTuner with only `HQPTUNER_STATE_DIR` set puts every store in `Config.STORES` at `<folder>/<store name>`, from source and in a frozen build.
- With `HQPTUNER_STATE_DIR` unset or empty, a source run keeps every store, `backups` and `presets` included, under `state/` beside the package, and a frozen build keeps every store under the user data folder.
- Setting `HQPTUNER_CONNECTION_FILE` or any other of the nine former per-store variables moves no store.
- A "save password" login on an install with only `HQPTUNER_STATE_DIR` set answers 200 and leaves `connection.json` and `login-secret.key` in that folder, even when the folder did not exist before.
- `README.md`'s configuration table holds the owner's `HQPTUNER_STATE_DIR` row verbatim and no row for a removed variable, and `CHANGELOG.md` `[Unreleased]` carries the owner's line, both in the same commit as the behavior change (CONTRIBUTING.md: every user-visible change lands with its entry in the same commit).
- `scripts/gate.sh make check` is green after every task.

## Context

- Locked: D-01 (setting name, `state_dir` field, flat layout, key beside the connection file, folder need not exist), D-02 (nine per-store variables no longer read), D-03 (defaults, empty is unset), D-04 (writes that follow a store get no handling), D-05 (debug log and junkcal stay off), D-06 (container gate accepts exactly `/state`), D-07 (harnesses redirect the folder; per-store pin tests replaced tests-first).
- This plan adds the folder and makes it the only store setting HQPTuner reads. The image, the conftest guard and the e2e stack gain `HQPTUNER_STATE_DIR` here but keep their now-dead per-store lines; Plan 2 removes those lines. That split keeps every commit green: the two gates demand the new pin and redirect the moment `state_dir` exists.
- Out of scope: `HQPTUNER_DATA_DIR`, `HQPTUNER_DEBUG_LOG`, `HQPTUNER_JUNKCAL_DIR`, `packaging/`, moving files an existing install wrote.

## Tasks

### Task 1: The container gate accepts a pin of exactly `/state`

- **Files:** scripts/gates/check_container_env.py, tests/gates/test_container_env.py
- **Reads:** scripts/gates/check_container_env.py#failures, tests/gates/test_container_env.py#test_a_path_field_pinned_to_a_sibling_of_state_is_one_failure
- **Decisions:** D-06
- **Pins:** tests/gates/test_container_env.py
- **Action:** Make `failures` treat a pinned value equal to `STATE` itself as inside `/state`, the same as a value under `/state/`. A sibling such as `/statefoo` or `/state-old/presets` stays a failure, so the check is "equal to the mount or under it", never a bare prefix match on `/state`. Update the module docstring, which says a pinned path "has to sit under `/state`", so it states the new rule in one sentence. Add no `EXEMPT` entry (D-06: owner-approved as a rule change, not an exemption). Write the test first and see it fail on the current gate.
- **Verify:** `scripts/gate.sh .venv/bin/pytest tests/gates/test_container_env.py -q` passes. Testing scope: one new case, a path field whose variable is pinned to exactly `/state` produces no failure line. Before the gate change that case is red by assertion, since the current gate answers "outside /state". The existing sibling cases already cover the wrong-prefix defect, and the shipped-pair case still passes. Add nothing more. Then `scripts/gate.sh make check` is green.

### Task 2: The image and both test harnesses name a state folder

- **Files:** Dockerfile, tests/conftest.py, tests/e2e/support/stack.py
- **Reads:** Dockerfile, tests/conftest.py#_state_never_touches_the_repo, tests/e2e/support/stack.py#_app_env
- **Decisions:** D-06, D-07
- **Action:** Add `HQPTUNER_STATE_DIR=/state` to the Dockerfile's `ENV` block, keeping the nine per-store pins for now: HQPTuner still reads them until Task 3, and dropping them first would leave the image writing under `/app`. In `tests/conftest.py`, make `_state_never_touches_the_repo` also set `HQPTUNER_STATE_DIR` to its session tmp directory itself, so the folder resolves every store to the path its nine variables give today. In `tests/e2e/support/stack.py`, make `_app_env` also set `HQPTUNER_STATE_DIR` to `tmp` itself, for the same reason. This has to land before Task 3. Once the store fields stop reading their own variables, a bare `Config()` in a test would otherwise resolve under the checkout's `state/`. A `Config(frozen=True)` would resolve under the machine's real user data folder (`tests/test_frozen_paths.py` builds one). Edit no existing line in either harness except to add the variable and keep its docstring true.
- **Verify:** `grep -c HQPTUNER_STATE_DIR Dockerfile tests/conftest.py tests/e2e/support/stack.py` shows at least 1 for each file. Today it shows 0 for all three. `scripts/gate.sh make check` is green, including `check_container_env.py` and `check_e2e_isolation.py`. No new test: the variable has no reader yet, and Task 3's tests and the green suite are the evidence.

### Task 3: Config resolves every store under the one folder

- **Files:** hqptuner/config.py, tests/test_state_folder.py, tests/test_frozen_paths.py, tests/api/login/test_state_folder_login.py, README.md, CHANGELOG.md
- **Reads:** hqptuner/config.py#Config, hqptuner/config.py#_store, hqptuner/config.py#_store_dir, hqptuner/paths.py#user_data_dir, hqptuner/api/factory.py#create_app, hqptuner/presets/store/export.py#_store_members, tests/test_frozen_paths.py#_clear_hqptuner_env, tests/api/login/test_login_route.py#build, README.md, CHANGELOG.md, CONTRIBUTING.md
- **Decisions:** D-01, D-02, D-03, D-04, D-05, D-07, D-09, D-10
- **Pins:** tests/test_frozen_paths.py, tests/gates/test_container_env.py, tests/api/login/test_login_route.py
- **Action:**
  - **Tests first.** Write the tests first and take the red run against the current `config.py` (docs/testing.md rule 8). The behavior, in the owner's terms:
    - With only `HQPTUNER_STATE_DIR` set, every store in `Config.STORES` is `<folder>/<Store.name>`, unfrozen and with `frozen=True` (AC1).
    - With it unset or set to an empty string, an unfrozen `Config` puts every store under the package's sibling `state/`, `backups` and `presets` included. A frozen one puts every store under `user_data_dir()`, `connection_file` included (AC2).
    - Setting any of the nine former variables changes no store's path (AC3).
    - With only the folder set, `debug_log` and `junkcal_dir` stay `None` (D-05).
    - The REST lane: an app whose `Config` names no store, with only `HQPTUNER_STATE_DIR` set to a folder that does not exist yet, answers 200 to a "save password" login with a new pair. Afterwards `connection.json` and `login-secret.key` sit in that folder and nowhere else (AC4). `tests/api/login/test_login_route.py` `build` and `log_in` show the pair and fake-daemon setup.
    - Default-case tests clear the conftest guard's variables first, the way `_clear_hqptuner_env` does (D-07). Default-case tests only construct `Config` and read paths; none writes a store.
    - The login test never clears the conftest guard's variables. "Only `HQPTUNER_STATE_DIR` set" means the test passes no store to `Config` and points `HQPTUNER_STATE_DIR` at its own fresh tmp folder; the guard's nine per-store variables stay as the guard set them. That is what makes its red run safe: against the reverted `config.py` the stores follow the guard's tmp paths, so the save lands there and the test fails by assertion on the folder's contents, and nothing is written to the checkout's `state/connection.json` or `state/login-secret.key`.
    - The unit, the assertions and the values are the test writer's to choose.
  - **`tests/test_frozen_paths.py`.** Under D-07, remove the `HQPTUNER_FAVORITES_FILE` override case from `FROZEN_PATH_CASES`: it pins the removed behavior. Also remove the store cases the new frozen-default tests subsume (rule 12). Keep the `data_dir` bundle case.
  - **The `state_dir` field.** Add a `Config` field `state_dir` (D-01), annotated plain `Path`, whose `default_factory` reads `STATE_DIR` through `_env`. That shape is the one both `scripts/gates/check_container_env.py` `path_fields` and `scripts/gates/testing/check_e2e_isolation.py` `settings_path_fields` collect, so the image pin and the e2e redirect from Task 2 are checked. A `Path | None` annotation or another reader would hide the field from one gate.
  - **Resolving the folder.** An empty value resolves exactly as unset (D-03). In `__post_init__`, resolve the folder first: unset gives `user_data_dir()` when frozen and the package's sibling `state/` otherwise, and a set folder wins in a frozen build too. Then set each store still at the sentinel to the folder joined with its `Store.name`, files and directories alike.
  - **Store fields.** The nine store fields stop reading any variable (D-02). They stay constructor parameters defaulting to the sentinel, because about 48 test modules pass them directly. `_store` and `_store_dir` existed only to split files from directories; fold them into the one folder rule. `Store.is_dir` stays, since `hqptuner/presets/store/export.py` `_store_members` reads it.
  - **Login secret.** `login-secret.key` needs no code change. `create_app` already puts it at `cfg.connection_file.with_name(LOGIN_KEY_FILE)`, which is now in the folder (D-01).
  - **What stays as is.** Leave `data_dir`, `debug_log` and `junkcal_dir` as they are (D-05). Give the park directory, safety copies, preset `store.json`/`active.json` and atomic-write temp files no handling of their own; they follow their store (D-04).
  - **README and changelog, same commit.** The nine variables stop being read in this task, so the docs that state it land in this task's commit (CONTRIBUTING.md). In `README.md`'s configuration table, delete the five rows for `HQPTUNER_BACKUP_DIR`, `HQPTUNER_PRESET_DIR`, `HQPTUNER_LIVE_PRESET_FILE`, `HQPTUNER_FAVORITES_FILE` and `HQPTUNER_AUTOPILOT_FILE`, and directly after the `HQPTUNER_DATA_DIR` row insert the owner's row verbatim (D-09): ``| `HQPTUNER_STATE_DIR` | `state/` in a checkout, the user's data folder in the apps | Writable folder for everything HQPTuner saves |``. Touch no other row or line. In `CHANGELOG.md`, under `## [Unreleased]`, add a `### Changed` section holding exactly one entry, verbatim (D-10): `- **HQPTuner's state folder location can now be defined** through an environment variable. This replaces defining each file's location.` Place it where `scripts/gates/check_changelog.py`'s heading order puts it relative to the existing `### Fixed` (Keep a Changelog order puts Changed before Fixed). Owner copy ships character for character: no em dash, no rewording. If the pre-commit changelog trivia judge refuses the line, change nothing: stop and raise it to the owner with the judge's line quoted (flagged assumption in CONTEXT).
  - **Comments.** Rewrite every comment and docstring in `config.py` that would turn false. That covers the `_UNSET_PATH` note about keeping an `_env` fallback for the container gate, the per-field notes naming a "bind-mounted state dir", the `Store` docstring naming `_store`/`_store_dir`, and the `__post_init__` docstring. State present behavior only, no history (triviajudge).
- **Verify:**
  - `scripts/gate.sh .venv/bin/pytest tests/test_state_folder.py tests/test_frozen_paths.py tests/api/login/test_state_folder_login.py -q` passes.
  - Red run, with the new tests kept and `hqptuner/config.py` reverted to the task's base, fails by assertion on:
    - every folder-set case, unfrozen and frozen;
    - every former-variable case;
    - the unfrozen `backups` and `presets` default cases;
    - the login case.
  - The other default cases, the frozen-unset ones and the `debug_log`/`junkcal_dir` cases are characterization of kept behavior. They are exempt from the bite and must be named so in the hand-back.
  - Testing scope: those cases are the outcomes. Existing route tests already cover store reads and writes through explicit paths, so add nothing beyond these.
  - `scripts/gate.sh make check` is green, including `check_container_env.py`, which now sees `state_dir` pinned to `/state`.
  - `grep -n '"CONNECTION_FILE"\|"BACKUP_DIR"\|"AUTOPILOT_FILE"' hqptuner/config.py` prints nothing.
  - After the red run, `git status --short state/` shows nothing the run wrote: no `state/login-secret.key` and no change to `state/connection.json`.
  - The README holds exactly one line equal, character for character, to the owner's row quoted in Action. Check it by comparing the line `grep -n HQPTUNER_STATE_DIR README.md` returns against that row, or with a `grep -cxF` whose pattern is the row read from a file, never retyped through shell quoting. Today no such line exists. `grep -c 'HQPTUNER_BACKUP_DIR\|HQPTUNER_PRESET_DIR\|HQPTUNER_LIVE_PRESET_FILE\|HQPTUNER_FAVORITES_FILE\|HQPTUNER_AUTOPILOT_FILE' README.md` prints 0. Today it prints 5.
  - `grep -cF "- **HQPTuner's state folder location can now be defined** through an environment variable. This replaces defining each file's location." CHANGELOG.md` prints 1. `.venv/bin/python scripts/gates/check_changelog.py CHANGELOG.md` exits 0.

## Notes

- Plan shape follows the CONTEXT directive (multiple plans). The plan-graph convention puts test-pin edits in the last plan. Here they sit beside the behavior they pin instead: the repo requires tests-first with a red bite run, and `~/dev/CLAUDE.md` 11.4 forbids committing a red gate. Leaving `tests/test_frozen_paths.py`'s override case in place would turn `make check` red at Task 3.
- In a `.claude/worktrees/*` checkout, run gates as `PYTHONPATH=$(pwd) scripts/gate.sh make check` (repo `CLAUDE.md`).
- This checkout has no container (`CLAUDE.local.md`): work ends at `make check`, with no `/task-check` and no reviewer runs against :8090.
- The image change in Task 2 is checked by the gate and the shipped-pair test only. Building the image is the CI `smoke` job's business.
