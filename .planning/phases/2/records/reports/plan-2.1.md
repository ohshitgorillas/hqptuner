PLAN CHECKPOINT: blocked

Plan: .planning/phases/2/PLAN-2.md

Tasks: 0 of 4

| Task | Commit | Note |
|---|---|---|
| 1 - Under a host pin the panel holds the pinned address and never sweeps | uncommitted (staged) | Tests written first; bite run red by assertion on all three new tests (31, 32, 33, failureType testCodeFailure). After the change `scripts/gate.sh node --import ./tests/js/support/vendor-resolve.js --test tests/js/store/setup.test.js` printed `exit=0`; existing test bodies unchanged (diff adds the `openSetup` import and an appended section only). eslint, prettier, tsc (both), knip clean. Commit refused by pre-commit filepawl: `hqptuner/static/store/setup.js: over watch line 400 (416 lines); run filepawl accept hqptuner/static/store/setup.js`. Ran `filepawl accept` per the project rule; it writes `.filepawl.toml`, which is outside this plan's lease, so lease-check returns `ok:false undeclared [.filepawl.toml]`. |

Deviations: [deviation] the plan's files: lease omits `.filepawl.toml`, but `hqptuner/static/store/setup.js` crosses filepawl's 400-line watch line (397 before, 416 after Task 1, more after Task 2), and the project rule (`filepawl accept` is run without asking) puts the allowance entry `"hqptuner/static/store/setup.js" = { lines = 416 }` in `.filepawl.toml`, which must ride the commit. Stopped at the lease gate.

Open items: `pinnedHost` is module-private in Task 1 (knip flags an unused export); Task 3 exports it when `Setup.js` reads it. State at stop: `hqptuner/static/store/setup.js`, `tests/js/store/setup.test.js` and `.filepawl.toml` are staged, nothing committed.
