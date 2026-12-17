# Task: issue-14-form-502-test

## What shipped

- Added a REST test that a ready app whose 8088 /matrix and /speakers pages were refused answers daemon_read_failed on GET /api/matrix and /api/speakers (issue #14). Characterization; bite by mutating the ensure_form branch.

## Commits

| Task | Commit | Description |
| --- | --- | --- |
| 1 | 58107e00c5841d9c6398933b48ec4582223c4532 | test: a ready app whose matrix or speakers page was refused reports the failed read |

## Files

### Task 1: issue-14-form-502-test

- **Files:** tests/api/test_api_errors.py
