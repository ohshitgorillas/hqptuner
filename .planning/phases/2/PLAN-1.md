---
phase: 2
plan: 1
requirements: []
files:
  - hqptuner/core/connection.py
  - hqptuner/api/routes/status.py
  - hqptuner/api/login.py
  - hqptuner/api/routes/connection.py
  - docs/openapi.json
  - docs/architecture.md
  - tests/api/login/test_pinned_mismatch.py
  - tests/api/test_api_health.py
  - tests/api/login/test_login_route.py
---

# Phase 2: Pinned host login - Plan 1: The server honours a pinned host

## Goal

On an install whose environment pins the host, logging in is not refused because the login screen holds another spelling of that address.

## Must be true when done

- With `HQPTUNER_HQP_HOST` set to a non-empty value, `GET /api/health` answers that address; with the variable unset or blank, it answers no address.
- With the host pinned, `POST /api/login` naming a different host with a valid pair is answered 200 with a login cookie, and HQPTuner checks the pair against, and stays connected to, the pinned host.
- With the username or password pinned, a login naming a different username or password is still refused 403 `login_values_pinned`, before anything is sent or written.
- With nothing pinned, a login naming a host is checked against that host and retargets to it, as today.
- `docs/architecture.md` no longer says a login naming a different pinned host is refused.

## Context

- D-02: the health field is read through `_pinned`/`_ENV_HOST` in `hqptuner/core/connection.py`, so a blank variable is no pin. D-03: a login under a host pin uses the pinned host; username and password pins keep refusing. D-06: the host case of the login route's pinned-refusal test is replaced tests-first. D-07: the architecture pin rule and error-table row are rewritten.
- Flagged assumption kept (CONTEXT): `POST /api/connection` keeps refusing a sent host that differs from a host pin; `record_from` and `pinned_mismatch` keep their behavior, and `tests/api/surface/test_connection_host_rule.py` stays green unchanged.
- Layering `api > core`: the api reads the pin through a public function of `hqptuner/core/connection.py`, never by importing `_pinned` or `_ENV_HOST`.
- Out: address-spelling matching; username and password pin handling; installs pinning nothing; every frontend file (Plan 2).

## Tasks

### Task 1: The core answers which host the environment pins

- **Files:** hqptuner/core/connection.py, tests/api/login/test_pinned_mismatch.py
- **Reads:** hqptuner/core/connection.py#_pinned, hqptuner/core/connection.py#host_is_unchosen, tests/api/login/test_pinned_mismatch.py#test_a_value_the_environment_does_not_pin_never_mismatches, docs/testing.md
- **Decisions:** D-02, D-03, D-06
- **Pins:** tests/api/login/test_pinned_mismatch.py
- **Action:** Tests first (`docs/testing.md` rules 8, 15, 17; read it before writing any test). Add one public function to `hqptuner/core/connection.py` whose return value is the host address the environment pins, or None when `HQPTUNER_HQP_HOST` is unset or blank. It decides through `_pinned(_ENV_HOST)`, so an empty or whitespace-only variable is no pin, the same reading `host_is_unchosen`, `stored_form` and `layer_onto_config` already take. It is the one reader both the health route (Task 2) and the login (Task 3) use, so neither reaches into `_pinned` or `_ENV_HOST` from `hqptuner/api/`. Return one type on every path (rule 17). Leave `pinned_mismatch`, `PinnedMismatch`, `_differs`, `stored_form`, `layer_onto_config` and `host_is_unchosen` unchanged: the Connection-panel save still uses `pinned_mismatch`'s host verdict (flagged assumption), so its existing parametrized cases in `tests/api/login/test_pinned_mismatch.py` still pin live behavior and stay as they are (see Notes on D-06). The behaviors, in the owner's terms: a non-empty pin is answered as the pinned address; an unset variable is no pinned address; a blank variable is no pinned address. The test writer chooses the unit, lane, assertions and values, and may place the tests in `tests/api/login/test_pinned_mismatch.py`, the file that already tests the environment's pins. Docstring states the rule that holds now, with no narration of the change (triviajudge).
- **Verify:** Testing scope: three outcomes (pinned, unset, blank) at the pure-function lane; nothing else is covered yet and nothing more is needed here, because Tasks 2 and 3 test the wiring. Bite: the function is new, so a red run can only show an import error, which `docs/testing.md` rule 8 counts as no evidence. Discharge it statically: the hand-back names the null stub (the function present, answering None on every path) and states that the pinned-address test fails against it by assertion; the unset and blank tests pass against that stub and discriminate against an implementation that answers the raw variable, which the hand-back says. After the change, `scripts/gate.sh .venv/bin/pytest tests/api/login/test_pinned_mismatch.py -q` prints `exit=0`, and `git diff` shows no change to the body of `pinned_mismatch` and no removed test case in that file. Testing stops there.

### Task 2: Health carries the pinned host address

- **Files:** hqptuner/api/routes/status.py, tests/api/test_api_health.py, docs/openapi.json
- **Reads:** hqptuner/api/routes/status.py#HealthReport, hqptuner/api/routes/status.py#health, hqptuner/api/gate.py, tests/api/test_api_health.py#test_health_names_the_alias_in_the_image_and_loopback_outside_it_as_the_same_machine_address, scripts/gates/check_openapi.py
- **Decisions:** D-02
- **Pins:** tests/api/test_api_health.py
- **Action:** Tests first. Add a field to `HealthReport` carrying the host address the environment pins, filled in `health` from Task 1's core function. With nothing pinned it carries no address: serialize it as null, the way `unreachable_since`, `info` and `license` already serialize when they have nothing; do not set `response_model_exclude_none` or any route-wide omission, which would drop those fields' nulls that the page reads. Keep the route open (it is in `OPEN_PATHS`): D-02 accepts that any device reaching the app sees the pinned address before login. Give the field a comment in the style of `same_machine_address`'s, stating what it is and that the login screen reads it to show the address read-only. Then run `.venv/bin/python scripts/gates/check_openapi.py --write` so `docs/openapi.json` carries the field. The behaviors: with `HQPTUNER_HQP_HOST` set, `GET /api/health` answers that address in the new field; with it unset, the field holds no address. The test writer chooses lane and values; the existing `unserved_login` pattern in `tests/api/test_api_health.py` builds an app no daemon serves, which is enough since the value comes from the environment alone.
- **Verify:** Testing scope: AC1's two outcomes at the REST lane, which is the lowest lane observing the wire field; the blank-variable reading is already covered by Task 1 and is not repeated. Bite: with `hqptuner/api/routes/status.py` at its pre-task content, `scripts/gate.sh .venv/bin/pytest tests/api/test_api_health.py -q` fails by assertion on the pinned case (the field is absent from the answer). After the change the same command prints `exit=0`, and `.venv/bin/python scripts/gates/check_openapi.py` exits 0. Testing stops there.

### Task 3: A login under a host pin uses the pinned host

- **Files:** hqptuner/api/login.py, hqptuner/api/routes/connection.py, tests/api/login/test_login_route.py, docs/openapi.json
- **Reads:** hqptuner/api/login.py#login, hqptuner/api/login.py#LoginBody, hqptuner/api/login.py#login_write, hqptuner/api/login.py#_differs, hqptuner/api/routes/connection.py#refuse_pinned, hqptuner/api/routes/connection.py#record_from, hqptuner/api/routes/connection.py#checked_host, hqptuner/core/connection.py#layer_onto_config, tests/api/login/test_login_route.py#test_a_login_naming_a_value_the_environment_pins_differently_is_forbidden_before_anything_is_sent_or_written, tests/api/login/test_login_route.py#test_a_login_naming_another_host_is_checked_against_that_host, docs/testing.md
- **Decisions:** D-03, D-05, D-06
- **Pins:** tests/api/login/test_login_route.py#test_a_login_naming_a_value_the_environment_pins_differently_is_forbidden_before_anything_is_sent_or_written, tests/api/login/test_login_route.py#test_a_login_naming_exactly_the_pinned_values_logs_in, tests/api/login/test_login_route.py#test_a_login_naming_no_host_under_a_pinned_host_uses_the_pinned_host, tests/api/login/test_login_route.py#test_an_empty_pin_is_no_pin, tests/api/login/test_login_route.py#test_a_login_naming_another_host_is_checked_against_that_host, tests/api/login/test_login_route.py#test_an_accepted_login_naming_another_host_retargets_to_it, tests/api/surface/test_connection_host_rule.py#test_a_save_naming_a_value_the_environment_pins_differently_is_forbidden_and_writes_nothing
- **Action:** Tests first. Per D-06, remove `"host"` from the parametrize list of `test_a_login_naming_a_value_the_environment_pins_differently_is_forbidden_before_anything_is_sent_or_written`, keeping the `username` and `password` cases exactly as they are; the host case is replaced by new tests, never edited to pass. Write the new tests and run them red against the current `login` before changing it. The behaviors, in the owner's terms (AC4): under a host pin, a login naming a different host with a valid pair is accepted with a login cookie; under a host pin, such a login checks the pair against the pinned host and leaves HQPTuner connected to the pinned host, never the named one. Each is its own result (rule 17); the test writer chooses the assertions and values, and the existing `serve(host=ALIAS, ...)` pattern gives a second daemon at the named host to prove nothing goes there. Then change `login` so that, when Task 1's function answers a pinned host, the login uses the host in force (`cfg.hqp_host`, which `layer_onto_config` never moves off a pin) whatever `body.host` names, and otherwise keeps today's `checked_host((body.host or "").strip() or cfg.hqp_host)`. Use the host in force rather than the raw variable so `login_write`'s `_differs` compares like with like and a login naming another host under a pin writes nothing for the host. `refuse_pinned` then runs on that host, so under a host pin only a differing username or password can be refused, and its sentence names the credentials. Keep the refusal before anything is sent or written. Leave `record_from`, `write_connection`, `pinned_mismatch` and the save's refusal of a differing host unchanged (flagged assumption). Under a host pin the named host is not validated either: a login naming a host that is not a daemon address is answered as any other login under that pin, so `host_invalid` is refused only when no host is pinned. Text: rewrite the `login` docstring's `host_invalid` sentence so it states that it holds only when no host is pinned, rewrite its pin sentence and, if it states the host rule, `LoginBody`'s docstring, so each states the rule that holds now (a host pin wins over the named host; a username or password pin refuses a different value); correct the comment in `record_from` that calls the save's pin rule "the login's rule", since the two now differ on the host. No narration of the change (triviajudge). Then run `.venv/bin/python scripts/gates/check_openapi.py --write`, since the docstrings feed `docs/openapi.json`. Keep `login` within xenon B/A/A by putting the host choice in one small function whose return value is the host.
- **Verify:** Testing scope: the two AC4 host outcomes are new and bite; the username and password refusals (kept parametrized cases), the omitted host under a pin, the empty pin and the unpinned typed-host and retarget cases (D-05) are already covered and must pass unchanged; the save's host refusal stays covered by `tests/api/surface/test_connection_host_rule.py`. Bite: with `hqptuner/api/login.py` at its pre-task content, `scripts/gate.sh .venv/bin/pytest tests/api/login/test_login_route.py -q` fails by assertion on both new tests (the login answers 403). After the change, `scripts/gate.sh .venv/bin/pytest tests/api/login tests/api/surface/test_connection_host_rule.py -q` prints `exit=0`; `git diff tests/api/login/test_login_route.py` shows the parametrize list losing only `"host"` and no other existing test body changed; `.venv/bin/python scripts/gates/check_openapi.py` exits 0. Testing stops there.

### Task 4: The architecture states the host-pin rule for a login

- **Files:** docs/architecture.md
- **Reads:** docs/architecture.md
- **Decisions:** D-03, D-07
- **Action:** In the login paragraph of `docs/architecture.md` (the one opening "A browser logs in once"), rewrite the final sentence, which says a login naming a pinned host, username or password differently is refused 403 `login_values_pinned`. The rule now: a login whose pair or host differs from the one in force applies them as a Connection-panel save does; under a host pin (`HQPTUNER_HQP_HOST`, an empty value counting as unpinned) the login uses the pinned host whatever host it names; a username or password the environment pins (`HQPTUNER_HQP_USERNAME`, `HQPTUNER_HQP_PASSWORD`) cannot differ, and such a login is refused 403 `login_values_pinned` before any check is sent, any cookie is set or any record is written. Rewrite the error-table row for `login_values_pinned` so it names what still raises it: a login naming a username or password, or a Connection-panel save naming a host, username or password, that the environment pins to another value. Change no other sentence. Write the rule as what holds now, with no narration of the change (triviajudge). Keep each paragraph one soft-wrapped line. Write with `Edit`, never from the shell.
- **Verify:** `grep -c 'a host, username or password the environment pins' docs/architecture.md` prints `0` and `grep -c 'a login named a host, username or password' docs/architecture.md` prints `0` (both print `1` before the task). `grep -n 'pinned host' docs/architecture.md` shows the login paragraph stating that a login under a host pin uses the pinned host. `.claude/hooks/md-softwrap.py --check docs/architecture.md` and `scripts/gate.sh make check` print `exit=0` (doc-ref and trivia gates included). No test: this is documentation.

## Notes

- D-06 departure, one file: D-06 names the host cases of `tests/api/login/test_pinned_mismatch.py` as pinning the old rule. Under the flagged assumption the Connection-panel save keeps refusing a differing host through `pinned_mismatch`, so those cases (`host-differs` ADDRESS, `host-and-password-differ` ALL) still pin live behavior, and no replacement can be red against current code without changing the save. This plan keeps them unchanged and adds the core pin-reader tests to that file instead. If the owner wants the save aligned with D-03 too, `record_from` and `pinned_mismatch` change and `tests/api/surface/test_connection_host_rule.py`'s `host` case is released for replacement. Owner, 2026-12-04: under a host pin the page sends no host (D-01), so the Save never meets a differing host from HQPTuner. The Save and its tests stay unchanged. Do not raise it again.
- No step writes to hqplayerd: every test runs offline against the suite's fakes.
- Recalled: phases/2/CONTEXT.md D-02 and D-03 (phase 2) bind Tasks 1 to 3; v1.20.2/phases/4/SUMMARY.md (phase 4) records `smoke.sh` pinning `HQPTUNER_HQP_HOST=127.0.0.2` with a login naming no host, which these tasks leave working.
