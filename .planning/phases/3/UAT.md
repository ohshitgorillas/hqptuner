---
status: testing
phase: 3
fields_version: 1
started: 2026-12-07
updated: 2026-12-07
---

## Items

### 1. Clean start with only the state folder set
expected: Started from an empty temporary state folder with only HQPTUNER_STATE_DIR redirected, the app boots clean, writes its stores into that folder, and the browser suite runs against real responses. (ci: e2e)
origin: smoke
status: pass
first_pass: pass
source: model
evidence: HQPTUNER_CHROMIUM=/usr/lib64/chromium-browser/headless_shell scripts/gate.sh make test-e2e at b587102a -> exit=0, '108 passed, 3653 deselected, 2 warnings in 137.20s'; tests/e2e/support/stack.py:194 redirects only HQPTUNER_STATE_DIR to a fresh tmp folder; no process left behind.

### 2. Every store resolves under the state folder
expected: With only HQPTUNER_STATE_DIR set, every store in Config.STORES and login-secret.key resolve to <folder>/<store name>, from source and in a frozen build. (ci: check)
criterion: AC1
status: pass
first_pass: pass
source: verifier
evidence: hqptuner/config.py:160,241-245; factory.py:86 login key beside connection_file; tests/test_state_folder.py:104 (18 cases) passed by name; env -i probe shows all nine stores and login-secret.key under the named folder, source and frozen.

### 3. Unset or empty folder falls back to the defaults
expected: With HQPTUNER_STATE_DIR unset or empty, a source run resolves every store, backups and presets included, to state/<store name> beside the package, and a frozen build resolves every store to the user data folder. (ci: check)
criterion: AC2
status: pass
first_pass: pass
source: verifier
evidence: hqptuner/config.py:31-42,63; tests/test_state_folder.py:113,122 passed by name; probe: source -> <checkout>/state (backups, presets under it), frozen -> /home/u/.local/share/hqptuner.

### 4. Former per-store variables are ignored
expected: Setting any of the nine former per-store variables (for example HQPTUNER_CONNECTION_FILE) changes no store's path. (ci: check)
criterion: AC3
status: pass
first_pass: pass
source: verifier
evidence: No reader of the nine names in hqptuner/ or scripts/; tests/test_state_folder.py:130 (9 cases) passed by name; probe with HQPTUNER_CONNECTION_FILE set left connection_file under the folder.

### 5. Save-password login writes only into the folder
expected: With only HQPTUNER_STATE_DIR set to a writable folder, a save-password login answers 200 and writes connection.json and login-secret.key in that folder and nowhere else. (ci: check)
criterion: AC4
status: pass
first_pass: pass
source: verifier
evidence: tests/api/login/test_state_folder_login.py:18 passed by name: 200 and both connection.json and login-secret.key in a folder that did not exist; writers take paths only from cfg (factory.py:60,86).

### 6. Image pins the state folder alone
expected: The Dockerfile's only store setting is HQPTUNER_STATE_DIR=/state, and every store resolves to the same /state/... path the image's nine pins gave before this phase. (ci: check)
criterion: AC5
status: pass
first_pass: pass
source: verifier
evidence: Dockerfile:38-40; tests/test_state_folder.py:159 (9 /state paths from the real Dockerfile) passed by name; check_container_env.py exit 0.

### 7. Changelog, README and architecture name the folder
expected: CHANGELOG.md [Unreleased] ### Changed holds the owner-approved line `- **HQPTuner's state folder location can now be defined** through an environment variable.` verbatim (D-10 as corrected by the plan-1 deviation); README.md's configuration table holds the owner's HQPTUNER_STATE_DIR row verbatim and no row for a removed variable; docs/architecture.md §5.6 names HQPTUNER_STATE_DIR. (ci: check)
criterion: AC6
status: pass
first_pass: pass
source: verifier
evidence: CHANGELOG.md:7-9 corrected D-10 line verbatim; README.md:285 owner row verbatim, no former-variable row; docs/architecture.md:157-159 names HQPTUNER_STATE_DIR; docs/matrix-spec.md free of the two removed names.

## Summary

total: 7
passed: 7
failed: 0
pending: 0
skipped: 0
blocked: 0
reworked: 0
