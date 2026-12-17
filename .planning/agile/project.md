# Project

## From the old path

### What This Is

HQPTuner is a configuration interface for HQPlayer Embedded: a small Python backend and a no-build-step web frontend that drive a running `hqplayerd`, for HQPlayer users who find the stock web UI hard to learn. It ships publicly as a Docker image, deb and rpm packages, a macOS app and a Windows app. This tree is v1, which receives patches only: bug fixes and accommodations for new HQPlayer releases. New development happens in v2 (`~/dev/hqptuner2/`, branch `v2`).

### Core Value

A user on any supported platform installs HQPTuner, reaches it from their browser, and configures HQPlayer Embedded without endangering the running engine.

### Out of Scope

- New features - they go to v2
- v2 work - it happens in `~/dev/hqptuner2/` on branch `v2`
- Media playback and library management - Roon covers it
- HQPlayer Desktop - it has no port-8088 configuration lane for HQPTuner to drive
- Measuring HQPlayer's filter design (corner, transition width, roll-off, taps, attenuation) - proprietary unless published

### Constraints

- **Testing:** `docs/testing.md` is the binding testing policy: tests-first with a red bite run, lowest lane, no wall-clock waits, one assertion per test. Tests are never edited to pass.
- **Host safety:** hqplayerd is live production on the same machine; every write against it idle-gates first, restores what it changed and verifies by `State` readback.
- **Copy:** user-facing text and `CHANGELOG.md` entries ship only as owner-approved verbatim copy; em dashes are forbidden.
- **Gates:** every gate exemption is owner-approved per site before it is written; `--no-verify`, `SKIP=` and hook-config edits are off the table.
- **Layering:** imports follow `api > core > presets > lanes > engine > conf`, enforced by `lint-imports`.
- **Release:** `dev` to `beta` to `main`, promotion by the owner through `scripts/bump.sh` and `scripts/ship.sh`.

### Key Decisions

| Decision | Rationale | Outcome |
|----------|-----------|---------|
| Python backend plus a no-build-step Preact/htm frontend | One small process and no frontend toolchain | ✓ good |
| The running engine is the enumeration authority; shipped JSON joins by name | Shipped filter and modulator lists drift from the engine | ✓ good |
| Persistent settings via backup, surgical `hqplayerd.xml` edit, `POST /restore`, readback | Reaches settings the daemon's own form never exposed, and verifies them | ✓ good |
| The code's listen host stays `127.0.0.1`; packaging supplies `0.0.0.0` | A bare run stays private; the Linux unit, the container and the desktop apps opt into the network | - pending |
| macOS and Windows launch behind a tray icon, one instance per port | A desktop user needs a way to reopen and quit a windowless server | ✓ good |
| v1 is patch-only; `dev` is never merged into `v2` | v2 replaces v1, and both branches track their own `.planning/` | - pending |
