# Phase 1: Saved password survives a restart - Context

Gathered: 2026-12-02

Feeds: /cad-plan 1

## Scope boundary

In: the login route's rule for what a login writes to the install's connection record, so a "save password" login stores the password whatever other devices chose, and a "log in every time" login never clears a stored password for the same pair; the tests pinning the old rule, replaced tests-first; the rule text in `docs/architecture.md`, the `hqptuner/api/login.py` docstrings and `remembered()` docstring, `docs/openapi.json` regenerated; the owner's changelog line.

Out: per-client password storage (rejected, see D-01); the Connection panel save path (`POST /api/connection`); pinned-field handling; the login secret path; Phase 2 (pinned host login) and Phase 3 (one state folder setting); any login-screen or Connection panel wording.

Deferred: None

Plan shape: one plan (the owner left the size call open; agent's call: one write rule in one route plus its tests and text).

## Durable decisions

- D-01 (Storage model): the HQPlayer pair stays one record per install in `connection.json`, and any "save password" login stores the password in it: with no record, over a `remember: false` record, and when the pair is already in force but the record holds no password. A stock-pair login with no record still writes no file. The login checkbox keeps deciding that device's cookie lifetime as well. Rejected: per-client storage, each device's cookie carrying the pair encrypted with nothing on disk, because the 8088 lane would stay down after a restart until a logged-in device visits and it redesigns the login gate and the Connection save in patch-only v1. Evidence: `hqptuner/api/login.py:71-73`, `:105-106`, `hqptuner/api/routes/connection.py:157-166`, `hqptuner/core/connection.py:127`, `:230-241`, `hqptuner/api/gate.py:72`.
- D-02 (Several devices): a "log in every time" login never clears a stored password for the same pair; one device's choice never logs the whole install out at the next restart. A "log in every time" login that changes the pair or host writes the new pair with an empty password, as today. Rejected: last login wins; clearing on a same-pair session login. Evidence: `tests/api/login/test_login_route.py:176-191` (row `save-record-log-in-every-time`), v1.20.2 phase 4 D-01 (`.planning/records/ARCHIVE.md:94`).

## Decisions

- D-03 (Connection save): `POST /api/connection` keeps its current `remember` rule, `body.remember` or the held record's choice when omitted. Evidence: `hqptuner/api/routes/connection.py:225-227`, `:256-262`, v1.20.2 phase 6 D-02.
- D-04 (Pins): a field the environment pins keeps its current handling and is never copied to disk; on Small Green Computer units only the host is pinned, so the typed pair reaches the file. Evidence: `hqptuner/core/connection.py:186-227`.
- D-05 (Login secret): the login secret path does not change; a saved login already persists `login-secret.key`, and cookies fail today only because the pair fingerprint changes. Evidence: `hqptuner/api/login.py:110-111`, `hqptuner/core/login.py:62-92`, `hqptuner/api/factory.py:86`, `hqptuner/api/gate.py:72`.
- D-06 (Order): inside `login` the order stays: write the record, persist the secret, mint the cookie; an unwritable store answers 500 `store_unwritable` before any cookie is set. Evidence: `hqptuner/api/login.py:105-113`.
- D-07 (Tests): the `ask-record-save-password` row of `test_a_login_never_changes_the_stored_remember_choice` and `test_a_new_pair_over_an_ask_every_time_record_is_stored_without_a_password` pin the old rule and are replaced by tests-first tests red against current code, never edited to pass; the `save-record-log-in-every-time` row stays, since it pins D-02. Evidence: `tests/api/login/test_login_route.py:176-204`, `docs/testing.md` rule 8.
- D-08 (Text): the rule at `docs/architecture.md:47`, the module docstring at `hqptuner/api/login.py:4-5`, the `login` docstring at `:84-85` and the `remembered()` docstring are rewritten to the new rule; `docs/openapi.json` is regenerated, since `scripts/gates/check_openapi.py` fails on drift. Evidence: `docs/openapi.json:4362`.
- D-09 (Changelog): the only user-facing text is the owner's line under `[Unreleased]` `### Fixed` in `CHANGELOG.md`, verbatim: `- **HQPTuner remembers how different devices log in**, even after a restart.` Evidence: `CHANGELOG.md:5-9`, owner approval in this context pass.

## Acceptance criteria

"Restart" means a new app built over the same stores in the offline suite.

- [ ] AC1: On an install with no connection record, a "save password" login with a non-default pair, then a restart, leaves that browser's cookie accepted and the 8088 client built with that pair. (ci: check)
- [ ] AC2: Over a record holding `remember: false`, a "save password" login with a new pair, then a restart, leaves the cookie accepted and the record holding that password. (ci: check)
- [ ] AC3: After a "log in every time" login puts a non-default pair in force with no password on disk, a "save password" login with the same pair leaves the record holding that password. (ci: check)
- [ ] AC4: A "log in every time" login with a new pair writes the record with an empty password. (ci: check)
- [ ] AC5: A "log in every time" login with the same pair over a record holding a password leaves the record's bytes unchanged. (ci: check)
- [ ] AC6: `docs/architecture.md` no longer contains "`remember` on a login decides that browser's cookie alone and never the stored connection record" and contains a rule that a "save password" login stores the password for the install. (ci: check)
- [ ] AC7: `CHANGELOG.md` `[Unreleased]` `### Fixed` holds `- **HQPTuner remembers how different devices log in**, even after a restart.` verbatim. (ci: check)

## Flagged assumptions

- Plan shape is one plan - Likely; the owner did not answer the size question; if wrong: the planner splits it, at no cost to the decisions.
