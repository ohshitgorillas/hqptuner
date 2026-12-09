PLAN COMPLETE

Plan: /home/atom/dev/hqptuner/.planning/phases/6/PLAN-3.md

Tasks: 4 of 4

| Task | Commit | Note |
|---|---|---|
| 1 - A change to another matrix setting keeps ringlimit | f33ebe5d | parametrized kept/absent pair through presetconf.apply_edits, read back by the fake's adopter; rule 8 characterization clause, no red run; hqptuner/ diff empty |
| 2 - A pipeline edit keeps ringlimit | b04c073f | parametrized kept/absent pair for a matrix_pipelines edit; rule 8 characterization clause, no red run; hqptuner/ diff empty, test file diff additions only |
| 3 - A post-processing edit keeps ringlimit | c15011cb | parametrized kept/absent pair for a post_bauer_frequency edit; rule 8 characterization clause, no red run; hqptuner/ diff empty, test file diff additions only |
| 4 - Materializing a running matrix profile keeps ringlimit | ee4caa69 | parametrized kept/absent pair, saved "Night" with differing rows and chain and no ringlimit, apply with profile="Night"; a one-off check confirmed Night's rows and chain go live in this setup; rule 8 characterization clause, no red run; hqptuner/ diff empty, test file diff additions only |

Full suite: `make test` (workflow.test_command is null), 3597 passed, 184 deselected, exit 0.

Deviations: none

Open items: declined a case starting from a self-closing `<matrix .../>` (ensure_body) - the brief leaves it to the test writer and the Verify is met by the rendered matrix with a body; add it if a writer change touches ensure_body's start-tag rewrite. Declined a case starting from a matrix with no `<post_process>` chain (ensure_plugin) - the brief leaves it to the test writer and the Verify is met by an edit to the existing chain. Worktree environment: this worktree had no `.venv`, `node_modules` or initialized eqlab submodule; `.venv` and `node_modules` are symlinks to the main checkout's (as in the sibling worktree) and `hqptuner/static/vendor/eqlab` holds a file copy of the main checkout's submodule at the pinned commit 93adab8c, all untracked and uncommitted. The pre-commit pytest hook sets `PYTHONPATH` itself, so in a worktree it imports the main checkout's `hqptuner` and the coverage floor reads every file at 0%; each commit ran with `PYTEST_ADDOPTS` putting the worktree root first on pytest's `pythonpath`, so the hook's full suite and coverage floor measured this tree. No hook or config was edited.
