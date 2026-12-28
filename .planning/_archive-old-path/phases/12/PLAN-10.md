---
phase: 12
plan: 10
requirements:
  - STAT-01
files:
  - docs/spec/settings-classification.md
  - docs/spec/fields.md
  - hqptuner/fields/register.py
  - hqptuner/conf/xmledit.py
  - hqptuner/core/fieldvalues.py
  - tests/fields/test_field_register.py
  - tests/apply/test_form_parse.py
  - tests/apply/test_absent_targets.py
  - tests/core/test_field_unread.py
  - tests/api/test_config_reading.py
  - tests/engine/test_devicecaps.py
  - tests/core/test_station_save.py
  - hqptuner/static/store/ui/backends.js
  - hqptuner/static/store/schema/output.js
  - hqptuner/data/settings.json
  - tests/js/store/narrow/localbackends.test.js
  - tests/js/components/faceplate-drawers-output/drawers-output-backenddesc.test.js
  - .filepawl.toml
---

# Phase 12: Station builder - Plan 10: CoreAudio is a backend HQPTuner reads and writes

## Goal

A user can build a station from scratch in the Station builder, change one, and delete one, as `docs/spec/faceplate.md` "Station builder" describes it. This plan makes CoreAudio a backend HQPTuner reads and writes, with its device, the way ASIO and WASAPI already are, so the builder's direct Backend answer (Plan 13) can write it on a daemon whose form lists it.

## Must be true when done

- The spec names the CoreAudio fields HQPTuner reads and writes and the source they were taken from.
- A config whose backend is CoreAudio is read with its device and settings, and a save writes them to a `<coreaudio>` element the way `hqplayerd-readme.txt` §1.3.4 describes it.
- A station saved with the CoreAudio backend and a device loads with that device.
- On a daemon whose form lists CoreAudio, the Output drawer offers it as a backend and shows its device and settings.

## Context

- Locked: D-34 (CoreAudio read and written, with its device; readme §1.3.4: `device` numeric id optional, `dev_name` mandatory, plus `any_dsd`, `channel_offset`, `dac_bits`, `dualwire`, `pack_sdm`, and no `period_time`).
- Pattern: the Windows local backends. `docs/spec/settings-classification.md` "Windows daemon local backends" and its Basis line; `fields/register.py` `_ONE_ATTRIBUTE_FIELDS` `asio_*`/`wasapi_*` rows and `DEVICE_FIELDS`; `conf/xmledit.py` `PARENT`; `core/fieldvalues.py` `_BACKEND_PREFIX`; `store/ui/backends.js` `PREFIX`; `store/schema/output.js` `localBackend`.
- Flagged in CONTEXT, unclear: this host's daemon lists `alsa`, `network` and `combo` only, and no macOS form capture exists in `tests/support/fixtures/`. The CoreAudio /config form field names are in no source this repository holds. Task 1 settles them before any code names them.
- `hqptuner/fields/register.py` sits at its filepawl allowance (439 lines). It does not grow past it without the owner's ruling.
- `hqplayerd-readme.txt` is read through the hqpdoc MCP tools (`hqp_readme`), never `pdftotext`.

## Tasks

### Task 1: The spec names the CoreAudio fields and where they come from

- **Files:** docs/spec/settings-classification.md, docs/spec/fields.md
- **Reads:** docs/spec/settings-classification.md, docs/spec/fields.md, .claude/skills/live-daemon/SKILL.md
- **Decisions:** D-34
- **Action:** Establish the /config form field names a macOS hqplayerd serves for the CoreAudio backend value, its device and each §1.3.4 attribute HQPTuner keeps, and how the form names the device (by `dev_name`, by numeric `device`, or both), from a source that is the daemon's own: a /config page saved from a macOS hqplayerd, or Signalyst's published macOS hqplayerd package read as data only (strings and its default config, never executed, unpacked in its own empty directory), the way the Windows basis was read from the 6.0.2 Windows installer. Neither is on this host. Before fetching anything, return a `decision` checkpoint to the owner naming the two sources and asking which to use (or for the saved page). Never guess a name from the Windows pattern: a wrong name reads nothing and writes nothing. Then add a "macOS daemon local backend" paragraph beside the Windows one in `docs/spec/settings-classification.md`, with its Basis line naming the source and what is still unconfirmed, and the `<coreaudio>` row in `docs/spec/fields.md`'s element table and its device-field row. Markdown through `Edit`, soft-wrapped.
- **Verify:** human-verify: the owner's choice of source is quoted in the task's commit body. `grep -c "coreaudio" docs/spec/settings-classification.md docs/spec/fields.md` prints a count above 0 for each file (0 for each before). `.venv/bin/python .claude/hooks/md-softwrap.py --check docs/spec/settings-classification.md docs/spec/fields.md` exits 0. Testing scope: a doc edit; the names it records are what Task 2's tests are written against.

### Task 2: The server reads and writes CoreAudio with its device

- **Files:** hqptuner/fields/register.py, hqptuner/conf/xmledit.py, hqptuner/core/fieldvalues.py, tests/fields/test_field_register.py, tests/apply/test_form_parse.py, tests/apply/test_absent_targets.py, tests/core/test_field_unread.py, tests/api/test_config_reading.py, tests/engine/test_devicecaps.py, tests/core/test_station_save.py
- **Reads:** hqptuner/fields/register.py, hqptuner/conf/xmledit.py, hqptuner/core/fieldvalues.py#backend_standing, hqptuner/engine/devicecaps.py, hqptuner/core/checks/limitchecks.py#_device_field, docs/spec/settings-classification.md, docs/spec/testing.md
- **Decisions:** D-34
- **Pins:** tests/fields/test_field_register.py, tests/apply/test_form_parse.py, tests/core/test_field_unread.py, tests/api/test_config_reading.py, tests/engine/test_devicecaps.py
- **Action:** Tests first, run red. Behavior, under the field names Task 1 recorded: the register knows the CoreAudio backend's fields, each located at its §1.3.4 attribute of a `<coreaudio>` element under `<engine>` (the device at the attribute the daemon names it by, with `dev_name` written since the readme calls it mandatory); `DEVICE_FIELDS` names CoreAudio's device field, so the device announcement and the Connection check find a CoreAudio station's device; `backend_standing` reads a CoreAudio row as listed only when the form's `backend` select lists CoreAudio; a save that writes the CoreAudio backend and its device lands them in the station's file, and loading that station restores them. CoreAudio has no `period_time`, so no buffer field is invented for it. The Linux form capture lacks CoreAudio as it lacks ASIO and WASAPI, so the form-parse test leaves it out the same way. `register.py` stays within its 439-line allowance: the per-backend rows may be written as one generator over the local backends to make room. If they still cannot fit, stop and put the growth to the owner as a blocking question (`decision` checkpoint) before writing past the allowance; never split the file for it.
- **Verify:** `scripts/gate.sh .venv/bin/pytest -m "not live" --no-cov -q tests/fields/test_field_register.py tests/apply tests/core/test_field_unread.py tests/api/test_config_reading.py tests/engine/test_devicecaps.py tests/core/test_station_save.py` prints `exit=0`, and the new tests fail on Task 1's tree. `scripts/gate.sh make check` prints `exit=0` (filepawl, import-linter and the field-structure gate included). Testing scope: the register's CoreAudio locations and device field, listed or absent by the form, the device announcement found for a CoreAudio station, and one save-then-load round trip keeping the backend and device; stop there.

### Task 3: The Output drawer shows CoreAudio where the daemon offers it

- **Files:** hqptuner/static/store/ui/backends.js, hqptuner/static/store/schema/output.js, hqptuner/data/settings.json, tests/js/store/narrow/localbackends.test.js, tests/js/components/faceplate-drawers-output/drawers-output-backenddesc.test.js
- **Reads:** hqptuner/static/store/ui/backends.js#PREFIX, hqptuner/static/store/schema/output.js#localBackend, hqptuner/data/settings.json, .claude/skills/copy-rules/SKILL.md, docs/spec/settings-classification.md
- **Decisions:** D-34
- **Pins:** tests/js/store/narrow/localbackends.test.js, tests/js/components/faceplate-drawers-output/drawers-output-backenddesc.test.js
- **Action:** Load `copy-rules`. Tests first, run red. Behavior: on a daemon whose form lists CoreAudio, the Output drawer offers it as a backend and its section shows the device and the settings CoreAudio has (no buffer row, since it has no `period_time`); the narrowing questions that already reach ASIO's and WASAPI's own fields (device, DoP, DSD rate family) reach CoreAudio's. `settings.json` gains the CoreAudio backend option's description and its device's tooltip in the readme's own words (§1.3.4, cited in the entry's `source`); both are proposals until the owner approves them in Plan 15, and this task lists them in its report as such.
- **Verify:** both test files print `exit=0` through `scripts/gate.sh node --import ./tests/js/support/vendor-resolve.js --test <file>`, and the new tests fail on Task 2's tree. `scripts/gate.sh make check` prints `exit=0`. Testing scope: CoreAudio offered and its section drawn from a form that lists it, its device reached by the narrowing; the shared local-backend rows are already covered for ASIO and WASAPI; stop there.

## Notes

- This plan shares no file with Plan 9 and can run beside it. It leases no `.filepawl.toml`: no file it touches nears the 400-line watch line except `register.py`, whose growth is the owner's call (Task 2), and leaving the lease out keeps the builder plans from waiting on this plan's owner checkpoints.
- Task 1 needs the owner before anything is fetched; Task 2 may need the owner if `register.py` cannot hold the rows within its allowance.
- `make check` pins most of the host's 18 cores for minutes; say so before each run.
