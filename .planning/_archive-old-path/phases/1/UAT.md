---
status: testing
phase: 1
fields_version: 1
started: 2026-12-03
updated: 2026-12-03
---

## Items

### 1. Save-password login with no record survives a restart
expected: On an install with no connection record, a save-password login with a non-default pair, then a restart, leaves that browser's cookie accepted and the 8088 client built with that pair (ci: check)
criterion: AC1
status: pass
first_pass: pass
source: verifier
evidence: test_a_save_password_login_with_a_new_pair_stays_logged_in_across_a_restart[no-record] and test_a_save_password_login_with_a_new_pair_restarts_the_8088_lane_on_that_pair PASSED; hqptuner/api/login.py:106-108,156

### 2. Save-password login over a remember:false record survives a restart
expected: Over a record holding remember: false, a save-password login with a new pair, then a restart, leaves the cookie accepted and the record holding that password (ci: check)
criterion: AC2
status: pass
first_pass: pass
source: verifier
evidence: test_a_save_password_login_with_a_new_pair_stays_logged_in_across_a_restart[ask-record] and test_a_save_password_login_with_a_new_pair_over_an_ask_every_time_record_stores_the_password PASSED

### 3. Save-password login with the pair in force stores the password
expected: After a log-in-every-time login puts a non-default pair in force with no password on disk, a save-password login with the same pair leaves the record holding that password (ci: check)
criterion: AC3
status: pass
first_pass: pass
source: verifier
evidence: test_a_save_password_login_with_the_pair_a_log_in_every_time_login_put_in_force_stores_the_password PASSED; hqptuner/api/login.py:109-112

### 4. Log-in-every-time login with a new pair stores no password
expected: A log-in-every-time login with a new pair writes the record with an empty password (ci: check)
criterion: AC4
status: pass
first_pass: pass
source: verifier
evidence: test_a_log_in_every_time_login_with_a_new_pair_or_host_stores_it_without_a_password, six cases PASSED; hqptuner/core/connection.py:127

### 5. Log-in-every-time login with the same pair leaves a saved record untouched
expected: A log-in-every-time login with the same pair over a record holding a password leaves the record's bytes unchanged (ci: check)
criterion: AC5
status: pass
first_pass: pass
source: verifier
evidence: test_a_log_in_every_time_login_with_the_pair_in_force_leaves_a_saved_record_as_it_was PASSED (byte comparison); hqptuner/api/login.py:113

### 6. Architecture states the new login record rule
expected: docs/architecture.md no longer contains the old cookie-alone rule sentence and contains a rule that a save-password login stores the password for the install (ci: check)
criterion: AC6
status: pass
first_pass: pass
source: verifier
evidence: old sentence count 0 in docs/architecture.md; new rule at docs/architecture.md:47

### 7. Changelog carries the owner's line verbatim
expected: CHANGELOG.md [Unreleased] ### Fixed holds '- **HQPTuner remembers how different devices log in**, even after a restart.' verbatim (ci: check)
criterion: AC7
status: pass
first_pass: pass
source: verifier
evidence: verbatim fixed-string match under [Unreleased] ### Fixed in CHANGELOG.md

## Summary

total: 7
passed: 7
failed: 0
pending: 0
skipped: 0
blocked: 0
reworked: 0
