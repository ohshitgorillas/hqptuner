PLAN COMPLETE

Plan: .planning/phases/3/PLAN-1.md

Tasks: 3 of 3

| Task | Commit | Note |
|---|---|---|
| 1 - container gate accepts exactly /state | 66364b80 | new parametrized case in tests/gates/test_container_env.py (`/state` -> 0 failures, `/statefoo` -> 1). Red by assertion on the `/state` case before the gate change; 47 passed after; make check green |
| 2 - image and harnesses name a state folder | 0f8b7f51 | `HQPTUNER_STATE_DIR` added to Dockerfile ENV (`/state`), conftest `_state_never_touches_the_repo` and e2e `_app_env`; grep -c 1/1/1 (0 before); make check green |
| 3 - Config resolves every store under the one folder | 1aa8378f | prior run's staged work verified, not redone: targeted run (tests/test_state_folder.py, tests/test_frozen_paths.py, tests/api/login/test_state_folder_login.py) 83 passed; grep for CONNECTION_FILE/BACKUP_DIR/AUTOPILOT_FILE in config.py prints nothing. CHANGELOG line replaced with the owner-approved wording; `grep -cxF` = 1, check_changelog.py exit 0, md-softwrap --check exit 0. `scripts/gate.sh make check` exit=0. Lease check ok (6 staged, 11 declared). Pre-commit passed in full, `changelog entries are new work, not repeats (LLM judge)` Passed. Prior run's red-run bite proof: 32 failed by AssertionError against base config.py |

Final suite: `workflow.test_command` is null; ran the Makefile's `make test` through `scripts/gate.sh`: exit=0, "[ok] suite 56.1s".

Deviations:

- [deviation] D-10 locked the changelog line `- **HQPTuner's state folder location can now be defined** through an environment variable. This replaces defining each file's location.` The pre-commit `changelog-trivia` judge refused it (`CHANGELOG.md:9: states what code did in earlier release (defining each file individually)`). By owner ruling carried in the continuation dispatch, the entry shipped as the owner-approved replacement, verbatim: `- **HQPTuner's state folder location can now be defined** through an environment variable.` The judge passed it.

Open items:

- The login test's first draft asserted the state folder's exact contents. On green the folder also holds `presets/`, the preset store created at startup. It was narrowed to assert that `connection.json` and `login-secret.key` are in the folder, and re-run red against the base config.py by assertion: `(200, set()) == (200, {...})`.
- `docs/matrix-spec.md` lines 21 and 41 still name `HQPTUNER_MATRIX_MODE_FILE` and `HQPTUNER_DESCRIPTION_FILE`, which are no longer read. The file is outside this plan's lease.
- The per-store lines in the Dockerfile, tests/conftest.py `_REPO_PATH_ENVS` and tests/e2e/support/stack.py `_app_env` are dead now. Plan 2 removes them, as the plan states.
- The previous run's checkpoint report was rotated to `plan-1.1.md`.
