---
phase: 2
status: complete
completed: 2026-12-05
---

# Phase 2: Pinned host login - Summary

Under `HQPTUNER_HQP_HOST`, a login uses the pinned host whatever the login screen holds, `/api/health` carries the pinned address, and the login screen and Connection panel show that address in a read-only host field and never send a host of their own.

## What shipped

- `pinned_host()` answers which host the environment pins, `None` when unset or blank - `hqptuner/core/connection.py`
- `HealthReport.pinned_host`, null when nothing is pinned - `hqptuner/api/routes/status.py`, `docs/openapi.json`
- `_login_host` logs in at `cfg.hqp_host` under a host pin, else at the checked typed host - `hqptuner/api/login.py`, `hqptuner/api/routes/connection.py`
- The host-pin rule for a login stated in the architecture - `docs/architecture.md`
- Under a pin the store holds the pinned address, runs no discovery sweep, and the login and the save send no `host` - `hqptuner/static/store/setup.js`
- Under a pin the host input is read-only and holds the pinned address, Detect and "(enter it for me)" are not rendered, and the D-08 caption replaces the host help - `hqptuner/static/components/Setup.js`
- Tests at the REST lane (`tests/api/login/test_pinned_mismatch.py`, `tests/api/test_api_health.py`, `tests/api/login/test_login_route.py`), the store and component lanes (`tests/js/store/setup.test.js`, `tests/js/components/chrome/setup.test.js`) and one e2e case on the pinned stack (`tests/e2e/test_login.py`)
- Changelog line "**An address hard-coded when HQPTuner starts can't be changed.**" - `CHANGELOG.md`

## Commits

| Plan | Task | Commit | Description |
|---|---|---|---|
| 1 | 1 | 7c0bec38 | Core answers which host the environment pins |
| 1 | 2 | c7d2e724 | Health carries the pinned host address; OpenAPI regenerated |
| 1 | 3 | 5b2baba1 | A login under a host pin uses the pinned host |
| 1 | 4 | 65882680 | Architecture states the host-pin rule for a login |
| 2 | 1 | fc2fb1f6 | Under a pin the panel holds the pinned address and never sweeps; `.filepawl.toml` allowance for `setup.js` at 416 |
| 2 | 2 | b463be79 | Under a pin the login and the save send no host; `setup.js` allowance hand-edited to 426 |
| 2 | 3 | 3d50e9d1 | Under a pin the host row is read-only with the owner's caption; changelog line |
| 2 | 4 | c7baf06f | e2e: the pinned stack's login screen shows the host read-only |

## Deviations

- [deviation] Plan 2's `files:` lease omitted `.filepawl.toml`, which `filepawl accept` writes when `setup.js` crossed the 400-line watch line (416 lines). The coordinator added it to `PLAN-2.md`'s lease; committed in fc2fb1f6.
- [deviation] Task 2 grew `setup.js` from 416 to 426 lines, past its allowance. `filepawl accept` cannot raise an allowance, so on the owner's ruling the one `setup.js` line of `.filepawl.toml` was hand-edited to 426; committed in b463be79.
- [deviation] The pre-commit `changelog-trivia` judge refused the owner's D-09 line (`CHANGELOG.md:11: Describes mechanism (hard-coded at startup) instead of effect`), and that judge has no exemption mechanism. On the owner's direct order ("skip the fucking hook") the coordinator committed Task 3 itself with `SKIP=changelog-trivia` on that one commit; every other hook ran and passed. 3d50e9d1.
- [deviation] Task 4's e2e Verify failed to launch (`BrowserType.launch: Executable doesn't exist at /home/atom/.cache/ms-playwright/...`); it was re-run with `HQPTUNER_CHROMIUM=/usr/lib64/chromium-browser/headless_shell`, the host's system binary. No `playwright install` was run.

## Open items

- Under a host pin the login no longer runs `checked_host` on the pinned value, so a malformed pin reaches `check_pair` instead of answering `host_invalid` (plan 1 report).
- The D-09 changelog line passed no `changelog-trivia` judgment; `triviajudge-changelog --release` at the release bump judges `[Unreleased]` again and is expected to raise it.
- The run record's close for plan 1's executor carries no tokens, turns or duration: it was written before the figures arrived.

## Goal check

The eight commits in `a55dbf42..c7baf06f` plausibly deliver the goal. Criterion 1, a login on a pinned install with only username and password: `_login_host` takes `cfg.hqp_host` under a pin (5b2baba1), and the two new REST tests went from `(403, False)` and `(403, None)` on the old login to green (plan 1 report, task 3). Criterion 2, no other address offered or sent: the store holds the pinned address and runs no sweep (fc2fb1f6), `namedHost` returns `{}` under a pin so login and save carry no `host` key (b463be79, plan 2 report), the host field is read-only with no Detect and no fill link (3d50e9d1), and the e2e case on the pinned stack failed `assert [] == ['127.0.0.1']` before the change and passed 3 runs after (c7baf06f). Criterion 3, an unpinned install unchanged: the existing store and component tests pass with no body changed (plan 2 report, task 1), and `pinned_host()` answers `None` unset or blank so every pin branch is skipped (7c0bec38). The executors report `scripts/gate.sh make check` exit=0 at the end of each plan; I did not re-run the suite. Both blocking `risk_surface` reviews (plan 1 on auth and api_contract, plan 2 on untrusted_input) raised 0 findings. Nothing in the goal looks missing; the malformed-pin path above is outside the three criteria.

complete locally, not CI-verified
