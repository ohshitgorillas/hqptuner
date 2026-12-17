# Phase 2: Pinned host login - Context

Gathered: 2026-12-04

Feeds: /cad-plan 2

## Scope boundary

In: on an install whose environment pins the host (`HQPTUNER_HQP_HOST`), the host row on the login screen and in the logged-in Connection panel shows the pinned address read-only and the page sends no host; `/api/health` carries the pinned address; a login naming a different host under a host pin uses the pinned host; the host case of the pinned-refusal tests replaced tests-first; `docs/architecture.md` pin rule and error table, `docs/openapi.json` regenerated; the owner's changelog line.

Out: address-spelling matching of any kind; username and password pin handling (unchanged); installs pinning nothing (unchanged); the Docker-free pinned-value wording (86a9d9f4) and the Connection panel's address guidance (3b776c26, 5541e580), already on `dev`; Phase 3 (one state folder setting).

Deferred: None

Plan shape: multiple plans (owner: "Big", planning splits the work inside this phase).

## Durable decisions

- D-01 (Fix shape): under a host pin, the host row shows the pinned address read-only; discovery, Detect and "(enter it for me)" neither run nor show; the page sends no host. Rejected: hiding the row behind a yes/no flag; leaving the screen as today and fixing only the server. Evidence: `hqptuner/static/store/setup.js:241-254`, `:314-319`, `hqptuner/static/components/Setup.js:103-114`, `:216`; owner answer 2026-12-03 (session db435eba).
- D-02 (Open pin field): `GET /api/health` carries the pinned host address, absent when nothing is pinned, read through `_pinned`/`_ENV_HOST` so an empty variable is no pin. Any device that can reach the app sees it before login; accepted with D-01 over a yes/no flag. Evidence: `hqptuner/api/gate.py:25`, `hqptuner/api/routes/status.py:40-64`, `:90-110`, `hqptuner/core/connection.py:58`, `:138-140`, `.planning/security/DISPOSITIONS.md:163-167` (F-025).
- D-03 (Server under a host pin): a login naming a different host under a host pin is accepted and uses the pinned host, replacing the rule that such a login is refused 403 `login_values_pinned`. Username and password pins keep refusing a different value. Rejected: keep refusing. Evidence: `hqptuner/api/login.py:140-141`, `hqptuner/api/routes/connection.py:70-95`, `hqptuner/core/connection.py:152-170`, `docs/architecture.md:47`, `:271`; owner answer 2026-12-03 (session db435eba).

## Decisions

- D-04 (Both states): D-01 applies to the login screen and the logged-in Connection panel alike; a Save from the page is no longer refused for an address the app filled in. Evidence: `hqptuner/static/store/setup.js:135-138`, `:347-375`, `hqptuner/api/routes/connection.py:209-231`; owner answer 2026-12-03.
- D-05 (Unpinned installs): with nothing pinned, discovery fill, `hostTouched`, a typed host, the omitted-host rule and the v1.20.2 phase 6 new-host rules stay as they are; their existing tests pass unchanged. Evidence: `tests/js/store/setup.test.js:165-180`, `:351-367`, `tests/api/login/test_login_route.py:161-175`, `:326-333`.
- D-06 (Tests): the host case of `tests/api/login/test_login_route.py:293-308` (parametrized over `host`, `username`, `password`) and the host case of `tests/api/login/test_pinned_mismatch.py:15-31` pin the old rule and are replaced by tests-first tests red against current code, never edited to pass; the username and password cases stay. Evidence: `docs/testing.md` rule 8.
- D-07 (Text): `docs/architecture.md:47` and the error-table row at `:271` are rewritten to D-03; `docs/openapi.json` is regenerated for the health field. Evidence: `scripts/gates/check_openapi.py`.
- D-08 (Caption): under a host pin the help text under the host row is replaced by the owner's existing sentence, verbatim: "The address was hard-coded when HQPTuner started, so it can't be changed here." Evidence: `hqptuner/api/routes/connection.py:81`, `hqptuner/static/components/Setup.js:103-114`.
- D-09 (Changelog): `CHANGELOG.md` `[Unreleased]` `### Fixed` gains the owner's line, verbatim: `- **An address hard-coded when HQPTuner starts can't be changed.**` Evidence: `CHANGELOG.md:5-10`, owner approval in this context pass.

## Acceptance criteria

- [ ] AC1: With `HQPTUNER_HQP_HOST` set, `GET /api/health` answers the pinned address; with nothing pinned, it carries none. (ci: check)
- [ ] AC2: With the host pinned, the login screen and the logged-in Connection panel each show the pinned address in a host field that can't be edited, with "The address was hard-coded when HQPTuner started, so it can't be changed here." under it; neither shows "(enter it for me)", and a discovery answer does not change the field. (ci: e2e)
- [ ] AC3: With the host pinned, a login from the page sends no `host` and, with a valid pair, is accepted, even when the form held another address before. (ci: check)
- [ ] AC4: With the host pinned, `POST /api/login` naming a different host with a valid pair is accepted and HQPTuner connects to the pinned host; under a username or password pin, a different username or password is still refused 403 `login_values_pinned`. (ci: check)
- [ ] AC5: With the host pinned, a Connection panel Save from the page is not refused with `login_values_pinned`. (ci: check)
- [ ] AC6: With nothing pinned, the existing discovery, typed-host and new-host tests pass unchanged. (ci: check)
- [ ] AC7: `CHANGELOG.md` `[Unreleased]` `### Fixed` holds `- **An address hard-coded when HQPTuner starts can't be changed.**` verbatim, and `docs/architecture.md` no longer says a login naming a different pinned host is refused. (ci: check)

## Flagged assumptions

- `POST /api/connection` keeps today's server handling of a sent host under a host pin; the page sends none (D-04), so only a direct API caller reaches it - Likely; if wrong: the planner aligns it with D-03.
- Small Green Computer units run from source with no Docker, so `same_machine_address` there is `127.0.0.1` - Confident (ROADMAP overview); if wrong: no effect, since D-01 hides "(enter it for me)" under a pin.
