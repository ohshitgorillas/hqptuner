# Task: shared-app-per-module

## What shipped

- Each test module's apps now run on shared app shells: routes and event-loop thread built once per module, app state and lifespan fresh per test. Offline suite 56.3 s to 34.8 s, 3579 passed, green shuffled and per file alone.

## Commits

| Task | Commit | Description |
| --- | --- | --- |
| 1 | 0608afb25defbbd9cf0e69830e324556e5c4b8ef | test: run each module's apps on shared app shells |
| 1 | 805b5f96167609fd779c5b24dcd67d52f134919c | test: serve hand-built working apps on the module's shells |
| 1 | 0a25aa76de801e16815b67a57b678733652098c6 | docs: task plan shared-app-per-module |

## Files

### Task 1: shared-app-per-module

- **Files:** .planning/tasks/shared-app-per-module/PLAN.md, tests/api/login/test_login_route.py, tests/api/test_connection.py, tests/apply/overlap/__init__.py, tests/conftest.py, tests/support/apps.py
