PLAN CHECKPOINT: decision

Plan: .planning/phases/3/PLAN-1.md

Tasks: 2 of 3

| Task | Commit | Note |
|---|---|---|
| 1 - container gate accepts exactly /state | 66364b80 | new parametrized case in tests/gates/test_container_env.py (`/state` -> 0 failures, `/statefoo` -> 1; the absent-value form alone tripped the test-assertion gate, so it sits beside an acting case). Red by assertion on the `/state` case before the gate change (`assert ['state_dir: ...tside /state'] == []`); 47 passed after; make check green |
| 2 - image and harnesses name a state folder | 0f8b7f51 | `HQPTUNER_STATE_DIR` added to Dockerfile ENV (`/state`), conftest `_state_never_touches_the_repo` (session tmp) and e2e `_app_env` (`tmp`); grep -c shows 1/1/1 (0 before); make check green |
| 3 - Config resolves every store under the one folder | none (staged, commit refused by pre-commit `changelog-trivia`) | all work done and staged: hqptuner/config.py, tests/test_state_folder.py, tests/test_frozen_paths.py, tests/api/login/test_state_folder_login.py, README.md, CHANGELOG.md. Targeted run 83 passed; `scripts/gate.sh make check` green (exit=0; container gate "[ok] all 4 Path fields on Config are pinned under /state or exempt"); grep for "CONNECTION_FILE"/"BACKUP_DIR"/"AUTOPILOT_FILE" in config.py prints nothing; README owner row `grep -cxF` = 1, removed-rows count 0; changelog line `grep -cxF` = 1; check_changelog.py exit 0. Red run against base config.py: 32 failed, all by AssertionError, exactly the bite set (18 folder-set cases source+frozen, 9 former-variable cases, 4 source-default backup_dir/preset_dir unset+empty, 1 login case); `git status --short state/` empty after. Characterization, exempt from the bite: source-default cases for the other 7 stores, every frozen-unset/empty default case (all 9 stores incl. connection_file), and the debug_log/junkcal_dir cases |

Checkpoint: the pre-commit hook `changelog-trivia` (LLM judge "changelog entries are new work, not repeats") refused the owner's verbatim D-10 line. Per the plan, nothing was changed. Judge output: `CHANGELOG.md:9: states what code did in earlier release (defining each file individually)` `    - **HQPTuner's state folder location can now be defined** through an environment variable. This replaces defining each file's location.` Every other pre-commit hook passed on that attempt. The owner decides: approve revised wording for the entry, or rule on the judge. `--no-verify`/`SKIP=` stay off the table.

Deviations: none

Open items:

- The login test's first draft asserted the state folder's exact contents. On green the folder also holds `presets/`, the preset store created at startup. Before any green commit, it was narrowed to assert that `connection.json` and `login-secret.key` are in the folder. It was re-run red against the base config.py, by assertion: `(200, set()) == (200, {...})`.
- `docs/matrix-spec.md` lines 21 and 41 still name `HQPTUNER_MATRIX_MODE_FILE` and `HQPTUNER_DESCRIPTION_FILE`, which are no longer read. The file is outside this plan's lease.
- The per-store lines in the Dockerfile, tests/conftest.py `_REPO_PATH_ENVS` and tests/e2e/support/stack.py `_app_env` are dead now. Plan 2 removes them, as the plan states.
- Full suite not run: the dispatch stopped at a checkpoint before the final-suite step. `make check`, which includes the offline suite, was green on the staged task-3 tree.
