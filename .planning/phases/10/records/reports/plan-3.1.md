PLAN CHECKPOINT: structural

Plan: .planning/phases/10/PLAN-3.md

Tasks: 0 of 4

| Task | Commit | Note |
|---|---|---|
| 1 Every list reads the choices on the served reading | none (work done, uncommitted) | Production and migration finished in the working tree; `make test-js` exit=0, `eslint`, `prettier --check`, `knip` exit=0, `tsc -p jsconfig.json` clean. `tsc -p tsconfig.node.json` fails in two files outside the lease (below), so `make check` cannot be green and the commit is withheld. |
| 2 | not started | |
| 3 | not started | |
| 4 | not started | |

Task 1 working tree (all uncommitted, all inside the lease): `hqptuner/static/store/resolve.js` (`configByName` removed, `httpFieldMap` returns `{}` for a non-matrix entry, `config` import dropped), `hqptuner/static/store/ui/options.js` (`optionsFor` reads the served reading's `choices`, matrix kind unchanged, SDM prune kept), `hqptuner/static/model/store/reading.js` (`Choice` typedef, `choices` on `FieldReading`), `tests/js/support/readings.js` (`fieldReading` defaults `choices: []`), new `tests/js/store/faceplate-lists/served-choices.test.js` (red against the unchanged `options.js`: the four list cases failed on empty lists, the four current-value cases already passed), and the migrated seeds in 15 test files and the helpers `listsfixture.js`, `rendered/builderwire.js`, `rendered/filter-fields.js` (now returns `{ values }` of readings carrying choices, optional third argument `over`; its three consumers are all in the lease), `rendered/outputdrawer.js` (`seedForm` serves choices; `FIELD_TYPE` removed), `shaperfit-fixtures.js`. `grep -rn "config\.value\|configByName" hqptuner/static` prints nothing. Seeds that replaced a reading with a plain value (`drawer-plate.test.js` `runningOn`) now keep its choices. Assertions are unedited; `rate-cap.test.js` gained `async`/`await` on its three dither cases because seeding is asynchronous.

Block: `tsc -p tsconfig.node.json` reports `choices` missing from the `FieldReading` literals built by two fixtures outside the lease:
- tests/js/model/store/reading.test.js(52,46): TS2322, `reading()` returns a `FieldReading` without `choices`
- tests/js/store/core/readings.test.js(34,3): TS2322, `reading()` returns a `FieldReading` without `choices` Neither test is red at runtime. The fix is one `choices: []` line in each `reading()` fixture. Both files are outside the plan's `files:` lease, so the edit is withheld. The alternative, typing `choices` optional in the typedef, would weaken the served shape Plan 2 guarantees (always a list), so it was not taken.

Also found: `npm test` does not exist (`Missing script: "test"`); the JS suite is `make test-js`, used here for the brief's `npm test` verify.

Deviations: [deviation] the brief's Verify names `scripts/gate.sh npm test`; the repo has no such script, `scripts/gate.sh make test-js` was run instead (exit=0). Open items: add `tests/js/model/store/reading.test.js` and `tests/js/store/core/readings.test.js` to the lease so the two `choices: []` lines can land with Task 1. Declined fuller shape: `choicesOf` in `listsfixture.js` is module-private (knip flagged the export as unused).
