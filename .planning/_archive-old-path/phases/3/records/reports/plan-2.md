PLAN COMPLETE

Plan: .planning/phases/3/PLAN-2.md

Tasks: 4 of 4

| Task | Commit | Note |
|---|---|---|
| 1 - The image pins the folder alone | ec92c1d4 | Dockerfile ENV keeps STATE_DIR, LISTEN_HOST, IN_IMAGE; grep count 0; AC5 test added (characterization, docs/testing.md rule 8 exempt); bite confirmed by hand: STATE_DIR removed from ENV turns all 9 cases red, not committed; make check green |
| 2 - The conftest guard redirects the folder alone | 50b991c1 | _REPO_PATH_ENVS removed, guard sets HQPTUNER_STATE_DIR only; grep count 0; make check green; `find state -newer <marker>` after make check listed nothing |
| 3 - The e2e isolation gate covers the stores through the folder | 054d51b6 | Gate takes each Path field's variable from its reader; variable-less Path fields pass only as declared Stores; source-text seams path_fields/stores/redirected/failures; EXEMPT keeps data_dir only; tests-first in tests/gates/test_e2e_isolation.py; rule 8 bite discharged by null stub, run by hand: refusal cases failed by AssertionError (0 == 1), pass case passed by construction; gate exits 0 on checkout; make check green. First commit attempt refused by filepawl (a bare `== []` pass case), fixed by pairing it with the unset-folder case in one parametrized test |
| 4 - The e2e stack redirects the folder alone | cfd70e0b | Nine lines dropped from _app_env; stack grep 0; abuse.sh grep 0; reworked gate exits 0; the pre-rework gate run against the stripped stack exits 1 naming the nine variables (end-to-end evidence for the Task 3 pass case); make check green; make test-e2e green, 108 passed, with HQPTUNER_CHROMIUM=/usr/lib64/chromium-browser/headless_shell (first run without it: 101 setup errors, playwright's bundled browser absent on this host) |

Deviations: none

Open items: tests/api/test_connection_lane.py module docstring carries the same stale claim as test_connection.py ("conftest's guard covers the stores it knows by name"), same cause per ~/dev/CLAUDE.md 10.2, but the file is outside this plan's lease, so it is left unedited. docs/matrix-spec.md still names HQPTUNER_MATRIX_MODE_FILE and HQPTUNER_DESCRIPTION_FILE (must-be-true 2 covers docs/); Plan 3 of this phase owns that file and that removal.
