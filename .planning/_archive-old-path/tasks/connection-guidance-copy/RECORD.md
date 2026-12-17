# Task: connection-guidance-copy

## What shipped

- The Connection panel's host label and hint use the owner's wording and offer one same-machine address, health's new same_machine_address: the container-host alias in the HQPTuner image, 127.0.0.1 outside it. A login or save refused for a value the environment pins names the hard-coded address, credentials, or both, with no Docker wording. The daemon page link treats a configured alias as the server's own address. Changelog entry under [Unreleased] Fixed.

## Commits

| Task | Commit | Description |
| --- | --- | --- |
| 1 | 67d9dd14ffb051cd9d69eec17c00e45e4d32edf7 | docs: convert planning tree to Cadence layout 1 |
| 1 | 86a9d9f493b4ee99f3a03a83ff421e8d06fb4568 | fix: name the hard-coded connection values without Docker wording, and serve the same-machine address on health |
| 1 | 3b776c266153784730ce141fa90400b7ed70385d | fix: the connection panel's address guidance names HQPTuner's machine and the one same-machine address |
| 1 | 5541e58038ff74e2fb13f01671bc83c557805ed3 | fix: the daemon page link treats health's same-machine address as the server's own |
| 1 | dfb12cdc059ddbcec1d2d185595aae88ff74c30f | docs: task plan connection-guidance-copy |

## Files

### Task 1: connection-guidance-copy

- **Files:** .planning/STATE.md, .planning/records/.gitignore, .planning/records/ARCHIVE.md, .planning/records/DECLINED.md, .planning/records/FILED.md, .planning/records/state.json, .planning/tasks/connection-guidance-copy/ADJUDICATION-risk_surface-b97e8147-3b776c26.json, .planning/tasks/connection-guidance-copy/PLAN.md, .planning/tasks/connection-guidance-copy/REVIEW-risk_surface-b97e8147-3b776c26.json, CHANGELOG.md, docs/openapi.json, hqptuner/api/login.py, hqptuner/api/routes/connection.py, hqptuner/api/routes/status.py, hqptuner/config.py, hqptuner/core/connection.py, hqptuner/static/components/Setup.js, hqptuner/static/css/features/setup.css, tests/api/login/test_pinned_mismatch.py, tests/api/test_api_health.py, tests/js/components/chrome/setup.test.js
