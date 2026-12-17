# Task: share the app per test module

## Goal

The offline suite builds the full REST app around 750 times, once per test. Each build costs about 21 ms of setup, about 20 s of the 54 s suite. Half of that cost is FastAPI's per-instance route state, built on the first request to each route (`fastapi/routing.py:961`). The other half is `TestClient.__exit__` joining its portal thread. Remove both costs, and keep every test independent of every other.

## Change of course from the owner's choice

The owner chose one app per module with a per-test reset of every piece of state a test can change. The state map shows that such a reset cannot equal a fresh app:

- `ConnectionManager._stop` is one-way. After a lifespan shutdown the manager cannot run again (`hqptuner/core/manager.py:95`, `:162`).
- `presetops._migrated` is a one-shot flag (`hqptuner/presets/presetops.py:190`, `:392`).
- Several `Readings` fields are never reset on reconnect: `last_volume_write`, `credentials_ok`, `file_config`, `engine` and `device_caps` (`hqptuner/core/readings.py`).
- `cfg` is mutated in place by login and `POST /api/connection` (`hqptuner/core/connection.py:219-232`).
- `LoginSecret` caches its value in memory (`hqptuner/core/login.py:64-72`).
- The 8088 client holds digest state and counters (`hqptuner/conf/httpconf.py:192-208`).
- `VirtualClock.fall_silent` and `VirtualDeadline` are one-way. A clock never rewinds.
- The fake 8088's in-process `_take_lane_down` withdraws the registration, and a dict reset does not bring it back.

A reset would have to copy production construction into the tests and would drift whenever the app gains state.

What replaces it: each module shares one app *shell* and its portal thread. Each test still gets a fresh `create_app` for its own config: its state is swapped onto the shell, and its own lifespan runs on the shell's portal. The fake daemons stay per test, since they are in-process registrations and cost almost nothing. Nothing is reset. Every test runs on brand-new state, exactly as now. Only the route objects and the event-loop thread are shared.

A spike measured this, with two requests per build: 51.6 ms per build today, 12.4 ms on a shared shell, and 0.5 ms for `create_app` alone.

## What a shell may not share

- **Audit.** An app with `debug_log` set mounts `audit_router(manager.audit)`, which closes over one `AuditLog`. Such an app keeps the full build.
- **`setup=`.** A `setup=` callback adds routes of its own, so that app keeps the full build too.
- **The SPA mount.** It depends on `cfg.bundle`, so shells are keyed by `cfg.bundle`.
- **Concurrent apps.** Several apps can be alive in one test (`chain_api`, `gated_app`), so shells come from a pool, and a shell is lent to one app at a time.
- **Leftover tasks.** Tasks a test leaves on the loop used to die with the thread. They are now cancelled and awaited when the app's lifespan exits, as `asyncio.Runner` does at loop close.
- **The client.** Each app gets its own `TestClient` on the shared portal, so cookies, headers and `raise_server_exceptions` stay per test.

## Tasks

### 1. Shell pool behind `ready_app`

Files: `tests/support/apps.py`, `tests/conftest.py`.

Action:

- Add a per-module pool of app shells to `tests/support/apps.py`. A shell is a `create_app` result with a no-op lifespan, entered once in a host `TestClient` that owns the portal.
- Add `serve_app(app, raise_server_exceptions)`. It lends a free shell, swaps the app's `state` onto it, and runs the app's own lifespan on the shell's portal. It yields a fresh `TestClient(shell)` bound to that portal. On exit it runs the lifespan shutdown, cancels and awaits the tasks the app left behind, and returns the shell.
- `ready_app` routes through `serve_app` unless `setup` is given or `cfg.debug_log` is set.
- A module-scoped autouse fixture in `tests/conftest.py` closes the pool at module end.

Verify: `scripts/gate.sh .venv/bin/pytest -m "not live and not e2e" -q` is green. Its wall time is below the dev baseline of 56.3 s (`.suite-time.dev.json`). No test file is edited. The suite's existing tests are the behavior check, since this is test infrastructure and adds no behavior.

### 2. The remaining direct builders

Files: those test files under `tests/` that build `TestClient(create_app(...))` by hand for a working app whose subject is not the app's own start or stop. The candidates are `tests/apply/overlap/__init__.py:105`, `tests/matrix/test_park_release.py:65`, `tests/api/test_connection.py:69` and `tests/api/login/test_login_route.py:78`.

Action: move each fixture-level builder onto `serve_app`, test bodies untouched. Move one only where the measured build count it saves is worth the change. Leave alone any builder whose subject is startup, shutdown or the alias, such as `test_startup_bad_host.py` and `test_alias_marker.py`.

Verify: the suite is green, and its wall time is no higher than after task 1.

### 3. Isolation proof and the time baseline

Action:

- Run the offline suite twice in shuffled order (two seeds, through a scratch plugin outside the repo).
- Run each file that uses a shared shell on its own.
- Run `make check` through `scripts/gate.sh`.

Verify: both shuffled runs are green, every lone-file run is green, and `make check` is green. The suite-time gate records the lower time.

## Outcome

- Shipped `0608afb2`, the shell pool behind `ready_app` with its module-end close, and `805b5f96`, which moved the held-restore, connection and login-route fixtures onto `serve_app`. No test body changed.
- The offline suite went from 56.3 s to 34.8 s with 3579 passed. It is green shuffled within modules (seed 11) and across the suite (seed 22), with each of 232 files run alone, and under `make check`.
- Deviation: shells give each test fresh app state instead of resetting one shared app (see "Change of course").
- Left as full builds: audit and `setup=` apps, `unserved_login` (16 builds), the startup and alias tests, and `test_park_release` (1 build).
