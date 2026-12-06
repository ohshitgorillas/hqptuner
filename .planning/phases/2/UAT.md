---
status: testing
phase: 2
fields_version: 1
started: 2026-12-06
updated: 2026-12-06
---

## Items

### 1. Health carries the pinned host
expected: With HQPTUNER_HQP_HOST set, GET /api/health answers the pinned address; with nothing pinned, it carries none. (ci: check)
criterion: AC1
status: pass
first_pass: pass
source: verifier
evidence: status.py:68,114; test_health_names_the_host_the_environment_pins[pinned|unset] PASSED; test_the_pinned_host_is_the_non_empty_value_of_the_host_variable[pinned|unset|blank] PASSED.

### 2. Pinned host field is read-only on login and Connection panel
expected: With the host pinned, the login screen and the logged-in Connection panel each show the pinned address in a host field that can't be edited, with "The address was hard-coded when HQPTuner started, so it can't be changed here." under it; neither shows "(enter it for me)", and a discovery answer does not change the field. (ci: e2e)
criterion: AC2
status: pass
first_pass: fail
source: model
evidence: Verifier gap withdrawn: it asked for a test asserting the caption sentence, which docs/testing.md rule 9 forbids (every string born inside hqptuner/ is copy and stays out of assertions; nothing meaningful survives removing the wording). Caption is D-08 verbatim at hqptuner/static/components/Setup.js:114 (grep -c of the exact sentence: Setup.js 1, CONTEXT.md 2). Every assertable part of AC2 is covered: tests/js/components/chrome/setup.test.js test_under_a_pinned_host_the_{login_screen,connection_panel}_host_input_is_read_only_and_holds_the_pin, ..._has_no_fill_link, test_under_a_pinned_host_the_connection_panel_has_no_detect; tests/js/store/setup.test.js:506 test_opening_the_panel_under_a_pinned_host_sends_no_discovery_request, :513 test_a_discovery_answer_of_one_daemon_leaves_a_pinned_host_in_the_field; tests/e2e/test_login.py:95 read-only pinned host on the login screen. scripts/gate.sh make check exit=0 log=/tmp/gate-make-z0cfx5UV.log.
reported: behavior uncovered - the read-only field, the missing fill link and Detect, and the discovery guard all have passing tests, but no automated check exercises the AC2 caption 'The address was hard-coded when HQPTuner started, so it can't be changed here.' under a pin, and the testing policy requires one for every acceptance requirement.
severity: minor
cause: Plan 2 task 3 (3d50e9d1) added the D-08 caption in hostHelp() (hqptuner/static/components/Setup.js:111-115) but its component tests (tests/js/components/chrome/setup.test.js:205-227) assert only the read-only value, no fill link and no Detect; the e2e case (tests/e2e/test_login.py:95-98) asserts only the read-only host value. No test asserts the caption text under a pin on either the login screen or the Connection panel, so the acceptance requirement is uncovered (testing policy completion rule: uncovered acceptance requirement). Code is correct; the gap is coverage only.

### 3. Login from the page sends no host under a pin
expected: With the host pinned, a login from the page sends no host and, with a valid pair, is accepted, even when the form held another address before. (ci: check)
criterion: AC3
status: pass
first_pass: pass
source: verifier
evidence: setup.js namedHost/logIn send no host under a pin (JS ok 4828); login.py:83-85 uses cfg.hqp_host; test_a_login_naming_no_host_under_a_pinned_host_uses_the_pinned_host PASSED (200).

### 4. Login naming another host uses the pinned host
expected: With the host pinned, POST /api/login naming a different host with a valid pair is accepted and HQPTuner connects to the pinned host; under a username or password pin, a different username or password is still refused 403 login_values_pinned. (ci: check)
criterion: AC4
status: pass
first_pass: pass
source: verifier
evidence: login.py:83-85,153-154; test_a_login_naming_another_host_under_a_pinned_host_is_checked_at_the_pinned_host_and_answered_with_a_cookie, ..._stays_connected_to_the_pinned_host and the forbidden[username|password] cases PASSED.

### 5. Connection panel Save not refused under a host pin
expected: With the host pinned, a Connection panel Save from the page is not refused with login_values_pinned. (ci: check)
criterion: AC5
status: pass
first_pass: pass
source: verifier
evidence: setup.js:382 save sends no host (JS ok 4829); connection.py:216,221 falls back to the pin; test_a_save_over_a_pinned_host_leaves_it_out_of_the_file PASSED.

### 6. Unpinned installs unchanged
expected: With nothing pinned, the existing discovery, typed-host and new-host tests pass unchanged. (ci: check)
criterion: AC6
status: pass
first_pass: pass
source: verifier
evidence: Existing tests unchanged apart from appended pinned blocks; scripts/gate.sh make check exit=0, 3506 Python passed, JS 4931 pass 0 fail (/tmp/gate-make-xKHZk1VR.log).

### 7. Changelog line and architecture rule
expected: CHANGELOG.md [Unreleased] ### Fixed holds "- **An address hard-coded when HQPTuner starts can't be changed.**" verbatim, and docs/architecture.md no longer says a login naming a different pinned host is refused. (ci: check)
criterion: AC7
status: pass
first_pass: pass
source: verifier
evidence: CHANGELOG.md:11 verbatim under [Unreleased] ### Fixed; docs/architecture.md:47 and :271 no longer refuse a login naming another pinned host.

## Summary

total: 7
passed: 7
failed: 0
pending: 0
skipped: 0
blocked: 0
reworked: 1
