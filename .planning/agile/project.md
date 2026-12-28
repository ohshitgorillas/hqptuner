# Project

## From the old path

### What This Is

HQPTuner is a configuration interface for HQPlayer Embedded: a small Python backend and a no-build-step web frontend that drive a running `hqplayerd`, for HQPlayer users who find the stock web UI hard to learn. This repository holds v2, the faceplate rebuild of the interface, for private use and development only; v1 is developed in `~/dev/hqptuner/` and merged in.

### Core Value

Configuring HQPlayer Embedded is easier to learn and use than the stock UI, and never endangers the running engine.

### Out of Scope

- Media playback and library management - Roon covers it
- The convolution engine - Matrix DSP covers it
- HQPlayer Desktop - it has no port-8088 configuration lane for HQPTuner to drive
- Max rates at 32 kHz multiples - "Auto-rate family" is always forced to keep friendly rate options
- v1 development - it happens in `~/dev/hqptuner/` and is merged into this repository
- Measuring HQPlayer's filter design (corner, transition width, roll-off, taps, attenuation) - proprietary unless published
- Agent-written `CHANGELOG.md` entries - the v2 changelog is the owner's alone until handed back

### Constraints

- **Host safety:** hqplayerd is live production on the same machine - every write against it idle-gates first, restores what it changed and verifies by `State` readback.
- **Engine authority:** the running engine is the authority for names, IDs and ordering; static `data/*.json` joins by name.
- **Copy:** user-facing text ships only as owner-approved verbatim copy; em dashes are forbidden.
- **Gates:** every gate exemption is owner-approved per site before it is written; `--no-verify`, `SKIP=` and hook-config edits are off the table.
- **Layering:** imports follow `api > core > presets > lanes > engine > conf`, enforced by `lint-imports`.
- **Tests:** written tests-first with a red bite proof; tests are never edited to pass.

### Key Decisions

| Decision | Rationale | Outcome |
|----------|-----------|---------|
| Python backend plus a no-build-step Preact/htm frontend | One small process and no frontend toolchain | ✓ good |
| The running engine is the enumeration authority; shipped JSON joins by name | Shipped filter and modulator lists drift from the engine | ✓ good |
| Persistent settings via backup, surgical `hqplayerd.xml` edit, `POST /restore`, readback | Reaches settings the daemon's own form never exposed, and verifies them | ✓ good |
| v2 keeps the store, schema, lanes and API, and rebuilds the shell, components and CSS | The faceplate spec (`docs/spec/faceplate.md`) replaces v1's shell, not its backend | - pending |
| Wire names `preset` and `livepresets` stay; Station and Snapshot are UI names | Renaming the wire would break stored records and the API | ✓ good |
| Branches `dev` to `beta` to `main`, promotion by the owner through `scripts/ship.sh` | Each branch maps to a container tag (`:beta`, `:latest`) | ✓ good |
| The meter playhead stands one delay behind the stamps' line, each lead read at the wall time its event arrived, moves on the loop's `dt` and follows the line by a bounded share of wall speed, capped at the newest frame's end | A rush after a start put the stamps ahead of wall time, so an anchor taken at the first paint left each start a different lag; the line is read off arrival stamps so the resolution carries no paint term; `dt` comes only through the injected `Clock` seam (owner approval of `docs/spec/timing.md`, Phase 7 Plan 4) | - pending |
