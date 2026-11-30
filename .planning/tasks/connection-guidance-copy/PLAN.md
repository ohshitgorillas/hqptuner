# Task: connection-guidance-copy

The Connection panel's address guidance names the machine HQPTuner runs on, and shows the one same-machine address that fits the install: the container alias inside the HQPTuner image, `127.0.0.1` outside it. A login or save refused for a value the environment pins says which values were hard-coded, with no Docker wording. Copy is the owner's, verbatim.

## Task 1: the decisions, tests-first

Files: `hqptuner/core/connection.py`, `hqptuner/api/routes/status.py`, `hqptuner/api/routes/connection.py`, `hqptuner/api/login.py`, tests under `tests/core/` and `tests/api/`.

Action:

- `pinned_mismatch(host, username, password)` in `core/connection.py` returns a `PinnedMismatch` enum: `NONE`, `ADDRESS` (host differs only), `CREDENTIALS` (username or password differs, host does not), `ALL` (host and a credential differ). It replaces `pinned_differs`; both callers refuse on anything but `NONE` and hand the value to `LoginValuesPinnedError`, which picks the owner's sentence per value. Code and status stay `login_values_pinned` 403.
- `GET /api/health` gains `same_machine_address`: `Config.container_host_alias` when `Config.in_image`, `127.0.0.1` otherwise.

Verify: pure unit test of `pinned_mismatch` over the four outcomes with all three fields pinned, parametrized; REST test that health's `same_machine_address` is the fixture's alias in the image and loopback outside it. Bite: the health test goes red on HEAD by assertion (field absent reads `None`); `pinned_mismatch` is a new surface, discharged statically against a stub returning `NONE` (rule 8). Existing `login_values_pinned` REST tests stay green unchanged. Stop there: sentence choice is copy (rule 9).

## Task 2: the panel

Files: `hqptuner/static/components/Setup.js`, `tests/js/components/chrome/setup.test.js`.

Action: the host label becomes "The address where HQPTuner reaches HQPlayer Embedded:". `hostHelp()` reads "If HQPTuner and HQPlayer run on different systems, enter the IP address of the HQPlayer system above." then "If both run on the same system, use "<address>"" with one "(enter it for me)" link, the address being health's `same_machine_address`; with no health reading the same-system line is not drawn.

Verify: render test, parametrized over two fixture addresses, that the panel's fill links name exactly that address; red on HEAD by assertion (HEAD draws two fixed links). Stop there.

## Task 3: changelog

`CHANGELOG.md` `[Unreleased]`: "**The connection panel's guidance is now more clearly worded, and properly discriminates between Docker and other installs.**"

Verify: `scripts/gate.sh make check` green.

## Outcome

Shipped in `86a9d9f4` (pinned refusal names the hard-coded group; `/api/health` `same_machine_address`; changelog) and `3b776c26` (panel label, hint, one fill link). Bite: health and panel tests red on HEAD by assertion; `pinned_mismatch` red against a `NONE` stub on all four mismatch cases.

Deviations: the same-machine decision lives in `Config.same_machine_address` and health reads it off `manager.cfg`, keeping `health(manager, static)` callable as the existing tests call it; the health case joined `tests/api/test_api_health.py` because `tests/api` sits at its 30-file cap; the changelog entry landed under `### Fixed` in the first commit, the one with the first user-visible change; the address sentence reads "so it can't" for the singular; the dead `.setup-options` rule went with the list it styled.

Review: the `risk_surface` fire (auth, api_contract) raised one medium finding, which survived: a configured container-host alias offered by the fill link produced a daemon-page link the browser cannot follow. Fixed test-first in `5541e580`; the fix range matched no surface.
