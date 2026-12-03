---
task: enumerations-matrix-profiles
branch: v2
base: 63468fd7
---

# Task: serve the engine's matrix profile names on GET /api/enumerations

Owner question, 2026-12-02: why nothing can be picked from the Matrix Profile dropdown. Cause: the page decides which saved profiles the engine can switch to from `enums.matrix_profiles` (`hqptuner/static/store/matrix/profiles.js:30`), and `GET /api/enumerations` has never sent that key (live `:8090` sends `filters, junk_filters, mode, modes, rates, shapers`), so every saved profile is disabled and only `[Default]` is selectable. Commit 8f9a4c5c moved the page to that key without the server side.

Owner-approved behavior: the saved profiles the running engine lists are selectable in the Matrix Profile dropdown. Owner-approved home: the server sends the running engine's matrix profile names as `matrix_profiles` in the `GET /api/enumerations` body; the client is not changed.

Binding: no client change, no user-facing copy change, no `CHANGELOG.md` edit (the owner holds the v2 changelog), no gate exemption. No file is restored from history. Tests are written first and never edited to pass. Review is Cadence's `risk_surface` trigger, by owner order; the repo's `backend-reviewer` is not run.

## Task 1: tests, null stub, red, implementation

Files: `tests/engine/test_metadata.py`, `hqptuner/metadata_types.py`, `hqptuner/metadata.py`, `docs/spec/openapi.json`.

Action: add tests to `tests/engine/test_metadata.py` at the `merge_enumerations` lane: the merge serves the profile names the Engine view lists (two invented lists), and a merge asked again after the Engine lists a different set under the same enumerations object serves the new set. `backend` then adds `MergedEnums.matrix_profiles: list[str]` as a null stub filled with `[]`, runs the new tests red (assertion failures, not collection errors: `docs/spec/testing.md` rule 8 null-stub discharge), then fills it from `EngineView.matrix_profiles` with the merge's reuse of a previous result keyed on the profile list too. `docs/spec/openapi.json` is regenerated with `scripts/gates/check_openapi.py --write`.

Verify: testing scope is the two new tests only; the existing `GET /api/enumerations` 503 test and the JS profile tests (which already feed `enums.matrix_profiles`) cover the rest, and testing stops there. Red: `scripts/gate.sh .venv/bin/pytest tests/engine/test_metadata.py -q` against the null stub shows the new cases failing on `assert`. Green: the same run exits 0. `nice -n 19 scripts/gate.sh make check` exits 0. Live: after `/task-check`, `GET :8090/api/enumerations` carries `matrix_profiles` with the 12 names `/api/matrix` serves as `live_profiles`.

## Outcome

Shipped in b42a2c53: `MergedEnums.matrix_profiles` filled from `EngineView.matrix_profiles`, the merge's reuse also keyed on the profile list, `docs/spec/openapi.json` regenerated (new property and its `required` entry only).

Red against the null stub: 3 cases failed on `assert` (`assert [] == ['Default', 'fixture-mixdown']`, `assert [] == ['fixture-only']`, `assert [] == ['Default', 'fixture-saved']`). Green: the test file passes; `nice -n 19 scripts/gate.sh make check` exited 0; every pre-commit hook passed.

Deviation: none. `check_openapi.py --write` reflows the whole snapshot, so prettier was run on it to keep the diff to the new property.
