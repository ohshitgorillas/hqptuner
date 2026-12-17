---
phase: 2
plan: 2
depends_on: [1]
requirements: []
files:
  - hqptuner/static/store/setup.js
  - hqptuner/static/components/Setup.js
  - hqptuner/static/css/features/setup.css
  - tests/js/store/setup.test.js
  - tests/js/components/chrome/setup.test.js
  - tests/e2e/test_login.py
  - CHANGELOG.md
  - .filepawl.toml
---

# Phase 2: Pinned host login - Plan 2: The page shows a pinned host read-only

## Goal

On an install whose environment pins the host, logging in is not refused because the login screen holds another spelling of that address.

## Must be true when done

- With the host pinned, the login screen and the logged-in Connection panel each show the pinned address in a host field that can't be edited, with "The address was hard-coded when HQPTuner started, so it can't be changed here." under it.
- With the host pinned, neither screen shows Detect or "(enter it for me)", no discovery request is made, and nothing the page does changes the host field.
- With the host pinned, a user who enters only the username and password is logged in: the login sends no `host`, even when the form held another address before.
- With the host pinned, a Connection-panel Save sends no `host` and is not refused with `login_values_pinned`.
- With nothing pinned, discovery fill, `hostTouched`, a typed host and the omitted-host login behave as today, and their existing tests pass unchanged.
- `CHANGELOG.md` `[Unreleased]` `### Fixed` holds `- **An address hard-coded when HQPTuner starts can't be changed.**`.

## Context

- D-01 and D-04: under a host pin both panel states show the pinned address read-only; discovery, Detect and "(enter it for me)" neither run nor show; the page sends no host. D-05: unpinned behavior is untouched. D-08: the caption sentence, verbatim. D-09: the changelog line, verbatim.
- The pin reaches the page through the `/api/health` field Plan 1 added; its name is in `docs/openapi.json` under the `HealthReport` schema. Health is polled logged out and logged in (`store/sync.js`), so both states read it from the `health` signal.
- Copy: load the `copy-rules` skill before touching `Setup.js` or `CHANGELOG.md`. The only new text is D-08's sentence and D-09's line. Em dashes are forbidden. Tests never assert copy (`docs/testing.md` rule 9).
- This checkout has no container (`CLAUDE.local.md`): work ends at `make check`, with no `/task-check` and no hand-back URL from this tree.

## Tasks

### Task 1: Under a host pin the panel holds the pinned address and never sweeps

- **Files:** hqptuner/static/store/setup.js, tests/js/store/setup.test.js
- **Reads:** hqptuner/static/store/setup.js#openSetup, hqptuner/static/store/setup.js#runDiscovery, hqptuner/static/store/setup.js#detectHosts, hqptuner/static/store/setup.js#loadConnection, hqptuner/static/store/setup.js#fillHost, hqptuner/static/store/signals.js#health, tests/js/store/setup.test.js, docs/openapi.json, docs/testing.md
- **Decisions:** D-01, D-04, D-05
- **Pins:** tests/js/store/setup.test.js#test_discovery_fills_a_host_field_the_user_has_not_touched, tests/js/store/setup.test.js#test_discovery_leaves_a_host_the_user_typed_alone
- **Action:** Tests first (`docs/testing.md` rules 8, 15, 17 and its Frontend section; read it before writing any test). When the `health` signal carries a pinned host address, the store holds that address as the panel's host and no discovery runs: opening the panel (`openSetup`) makes no `/api/discover` request, `runDiscovery` and `detectHosts` make none and leave the host as it is, and `fillHost` does not change it. The host is the pinned address in both states, logged out included, where `onLoginRequired` opens the panel without reading `/api/connection`, and it follows the health reading that carries the pin even when that reading lands after the panel opened. Where the decision "is the host pinned, and to what" is read, keep it in one place in the store whose answer is the pinned address or none (rule 17), so Task 2 and Task 3 read the same answer. With no pinned address in health, every path is exactly today's (D-05). The behaviors, in the owner's terms: under a pin, opening the panel sends no discovery request; under a pin, a discovery answer of one daemon does not change the host; under a pin, the panel's host is the pinned address while logged out. The test writer chooses unit, assertions and values, using this suite's seams (assign `health`, fake `fetch` at the real paths, stub no store function).
- **Verify:** Testing scope: the three pinned outcomes above at the store lane; the unpinned discovery-fill and typed-host outcomes are already covered by the two pinned tests named in Pins and must pass unchanged. Bite: with `hqptuner/static/store/setup.js` at its pre-task content, `scripts/gate.sh node --import ./tests/js/support/vendor-resolve.js --test tests/js/store/setup.test.js` fails by assertion on each new test. After the change the same command prints `exit=0`, and `git diff tests/js/store/setup.test.js` shows no existing test body changed. Testing stops there.

### Task 2: Under a host pin the login and the save send no host

- **Files:** hqptuner/static/store/setup.js, tests/js/store/setup.test.js
- **Reads:** hqptuner/static/store/setup.js#logIn, hqptuner/static/store/setup.js#submitConnection, tests/js/store/setup.test.js, hqptuner/api/routes/connection.py#record_from
- **Decisions:** D-01, D-04, D-05
- **Pins:** tests/js/store/setup.test.js#test_save_while_logged_out_names_no_host_the_user_did_not_type, tests/js/store/setup.test.js#test_save_while_logged_out_sends_the_host_the_user_typed, tests/js/store/setup.test.js#test_save_while_logged_in_sends_no_login
- **Action:** Tests first. Using Task 1's single reading of the pin: under a host pin, `logIn` sends a body with no `host` key whatever the form held before, and `submitConnection` while logged in sends `POST /api/connection` with no `host` key and does not stop at the `"no-host"` verdict, since the server takes an omitted host as the one in force (`record_from`), which a pin already holds. Everything else in both bodies (username, password rules, `remember`) is unchanged, and with no pin both functions behave exactly as today (D-05). The behaviors (AC3, AC5): under a pin, a login from the page sends no host even when the form held another address; under a pin, a Connection-panel Save sends no host. The test writer chooses assertions and values.
- **Verify:** Testing scope: the two pinned outcomes at the store lane; the unpinned omitted-host and typed-host login cases are covered by the tests named in Pins and pass unchanged; the server's acceptance of an omitted host under a pin is already covered by `tests/api/login/test_login_route.py#test_a_login_naming_no_host_under_a_pinned_host_uses_the_pinned_host` and `tests/api/surface/test_connection_host_rule.py`. Bite: with `hqptuner/static/store/setup.js` at its post-Task-1 content, `scripts/gate.sh node --import ./tests/js/support/vendor-resolve.js --test tests/js/store/setup.test.js` fails by assertion on each new test (the body carries the form's host, or the save stops at `"no-host"`). After the change the same command and `scripts/gate.sh node --import ./tests/js/support/vendor-resolve.js --test tests/js/store/setup-verdict.test.js` print `exit=0`. Testing stops there.

### Task 3: Under a host pin the host row is read-only with the owner's caption

- **Files:** hqptuner/static/components/Setup.js, hqptuner/static/css/features/setup.css, tests/js/components/chrome/setup.test.js, CHANGELOG.md
- **Reads:** hqptuner/static/components/Setup.js#textRow, hqptuner/static/components/Setup.js#hostHelp, hqptuner/static/components/Setup.js#hostLink, hqptuner/static/components/Setup.js#Setup, hqptuner/static/css/features/setup.css, tests/js/components/chrome/setup.test.js, docs/design-system.md, CHANGELOG.md
- **Decisions:** D-01, D-04, D-08, D-09
- **Pins:** tests/js/components/chrome/setup.test.js
- **Action:** Load the `copy-rules` skill first; read `docs/design-system.md` before any CSS. Tests first. Under a host pin (Task 1's reading), in both the login screen and the logged-in panel: the host input shows the pinned address and cannot be edited (a read-only input, so it still reads and copies); Detect is not rendered; Connect stays on the logged-in panel as today; `hostHelp`'s two sentences and the "(enter it for me)" link are replaced by exactly one caption, D-08 verbatim, character for character: "The address was hard-coded when HQPTuner started, so it can't be changed here." Style the read-only field only with what `docs/design-system.md` already provides for a field that cannot be edited; if it provides nothing, add no CSS and leave `setup.css` untouched rather than invent a treatment. With no pin, the row, Detect, the two help sentences and the link render exactly as today (D-05). Add no other text. Behaviors (AC2, component lane): under a pin the host input is read-only and holds the pinned address; under a pin no Detect control is rendered; under a pin no "(enter it for me)" link (`.setup-fill`) is rendered; each in both states where the test writer judges the states differ. Tests select by `data-testid`, attributes and state classes, never by the caption's words (rule 9). Changelog (D-09; repo rule: the entry lands in the commit that makes the change visible): under `## [Unreleased]` `### Fixed` in `CHANGELOG.md`, below the existing bullets, add exactly this line: `- **An address hard-coded when HQPTuner starts can't be changed.**` Change nothing else in `CHANGELOG.md`.
- **Verify:** Testing scope: the three pinned render outcomes at the component lane; the unpinned panel is covered by the existing component tests, which pass unchanged; the caption is copy, so it is checked by grep, not by a test. Bite: with `hqptuner/static/components/Setup.js` at its pre-task content, `scripts/gate.sh node --import ./tests/js/support/vendor-resolve.js --test tests/js/components/chrome/setup.test.js` fails by assertion on each new test. After the change the same command prints `exit=0`. `grep -cF "The address was hard-coded when HQPTuner started, so it can't be changed here." hqptuner/static/components/Setup.js` prints `1` (it prints `0` before). `grep -cxF -- "- **An address hard-coded when HQPTuner starts can't be changed.**" CHANGELOG.md` prints `1` (it prints `0` before), and `git diff CHANGELOG.md` adds only that line. `scripts/gate.sh make check` prints `exit=0` (eslint, tsc, knip, jscpd, css-dead and the changelog gate included). Testing stops there.

### Task 4: The pinned stack's login screen shows the host read-only in a browser

- **Files:** tests/e2e/test_login.py
- **Reads:** tests/e2e/test_login.py#anonymous_page, tests/e2e/support/stack.py#_app_env, tests/e2e/conftest.py, docs/testing.md
- **Decisions:** D-01, D-02
- **Pins:** tests/e2e/test_login.py#test_logging_in_through_the_panel_lets_the_browser_fetch_gated_routes
- **Action:** The e2e stack already pins `HQPTUNER_HQP_HOST=127.0.0.1` (`_app_env`), so it is a pinned install. Add one browser case: on that stack, the login screen's host input is read-only and holds the stack's pinned address. It earns its place under `docs/testing.md` rule 15 because it is the only check of the seam between the real `/api/health` payload and the rendered panel; the store and component tests each fake one side. Do not add an e2e case for anything Tasks 1 to 3 cover at a lower lane: the logged-in panel reads the same health field, so it is not repeated here. Follow the file's policy notes: one plain `assert`, bounded waits, controls found by `data-testid` and attributes, never by words. The existing journey that logs in with only the username and password (Pins) must pass unchanged, which is success criterion 1 in a browser.
- **Verify:** Testing scope: the one seam outcome; everything else is covered below the browser lane. Footprint: one headless chromium plus one app process for a single module, well under 1 GB. Bite: with `hqptuner/static/components/Setup.js` and `hqptuner/static/store/setup.js` at their pre-plan content, `scripts/gate.sh .venv/bin/pytest -m e2e --no-cov -q tests/e2e/test_login.py` fails by assertion on the new case (the host input is editable). After Tasks 1 to 3, the same command prints `exit=0`, the existing cases included. Testing stops there.

## Notes

- The changelog line lands in Task 3, the commit that makes the read-only row visible, per the repo rule that a user-visible change and its entry share a commit. That departs from the plan-graph convention of a last plan for shared records; only this plan touches `CHANGELOG.md`, so no plan shares it.
- The owner sees visual changes at a hand-back URL, but this checkout has no container (`CLAUDE.local.md`), so this plan ends at `make check` and the e2e run. The read-only row reaches the owner's eyes when the work is ported to `v2`.
- Recalled: phases/2/CONTEXT.md D-01 (phase 2) binds Tasks 1 to 3; v1.20.2/phases/4/SUMMARY.md (phase 4) records the `pinned` verdict and `loginSentence` added so a `login_values_pinned` refusal reaches the login screen; both stay for username and password pins and for the save.
