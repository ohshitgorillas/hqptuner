# Task: enumerations-matrix-profiles

## What shipped

- GET /api/enumerations now serves matrix_profiles, the running engine's matrix profile names, so saved profiles the engine lists are selectable in the Matrix Profile dropdown again (broken since 8f9a4c5c). merge_enumerations reuses its last result only when the profile list is unchanged too. Tests written first and red against a null stub on assert; make check green. risk_surface (api_contract) fired, blocking gate: 0 raised, PASS.

## Commits

| Task | Commit | Description |
| --- | --- | --- |
| 1 | b42a2c5320c0738b646211466ac8c272796394d3 | fix(api): serve the engine's matrix profile names on /api/enumerations |
| 1 | 5b07946c9735931d4f8f8b0083efcc81f60aee02 | docs: task plan enumerations-matrix-profiles |

## Files

### Task 1: enumerations-matrix-profiles

- **Files:** .planning/tasks/enumerations-matrix-profiles/PLAN.md, docs/spec/openapi.json, hqptuner/metadata.py, hqptuner/metadata_types.py, tests/engine/test_metadata.py
