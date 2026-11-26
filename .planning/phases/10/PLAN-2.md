---
phase: 10
plan: 2
depends_on: [1]
requirements: []
files:
  - hqptuner/core/fieldreadings.py
  - hqptuner/core/fieldvalues.py
  - hqptuner/fields/model.py
  - hqptuner/fields/register.py
  - docs/spec/openapi.json
  - tests/core/test_field_choices.py
  - tests/core/test_field_unread.py
  - tests/api/test_config_reading.py
  - tests/api/test_push_config_reading.py
  - docs/spec/api.md
  - docs/spec/faceplate.md
  - .filepawl.toml
---

# Phase 10: Settings show their values and choices - Plan 2: The reading carries each setting's choices and names what it cannot read

## Goal

Every setting shows its current value and its full list of choices, and picking one stages a real change. This plan puts HQPlayer's own list of choices on each setting's served reading, and has `/api/config` name, with a reason, every setting it does not serve.

## Must be true when done

- Over a served `/config` form, the readings of Backend, Rate conversion, Remodulator structure, PCM rate conversion, the two device settings and every other select the form carries hold exactly the form's choices for that setting, in the form's order (D-09, AC1 server half).
- `/api/config` names, in a list apart from its fields and with a reason, every registered setting it leaves out of its fields; a served field still means "read" (D-07).
- Over a form whose `backend` select does not list a backend (ALSA, ASIO, WASAPI), that backend's settings are neither served nor named (D-06, AC5 server half).
- For every setting the page's drawers show from `/api/config`, the response over each committed real form either serves it or names it (AC5).
- `docs/spec/api.md`, `docs/spec/openapi.json` and `docs/spec/faceplate.md` "Controls (all)" state the new contract.

## Context

- `parse_config_form` already reads every select's options (`_parse_select` in `hqptuner/conf/formparse.py`); `_field` in `hqptuner/core/fieldreadings.py` drops them, and drops a whole field when its limits are incomplete.
- The register field names match the `/config` form's select names for every select the page lists. The `/matrix` lists stay on `/api/matrix` (out of scope).
- Choices carry the form's own values, the File domain. Output mode keeps the Engine index as its shown value (D-11); its served choices are the form's and the page does not use them for the mode control (Plan 4).
- Out: block count and the CUDA devices stay on `/api/engine` (D-08); any page text (D-07); `CHANGELOG.md`.

## Tasks

### Task 1: Each setting's reading carries the form's choices

- **Files:** hqptuner/core/fieldreadings.py, hqptuner/core/fieldvalues.py, hqptuner/fields/model.py, hqptuner/fields/register.py, docs/spec/openapi.json, tests/core/test_field_choices.py, tests/api/test_config_reading.py, tests/api/test_push_config_reading.py, .filepawl.toml
- **Reads:** hqptuner/core/fieldreadings.py#FieldReading, hqptuner/core/fieldreadings.py#_field, hqptuner/core/fieldvalues.py#_file_value, hqptuner/conf/httpforms.py#SelectOption, hqptuner/conf/formparse.py#_parse_select, scripts/gates/check_openapi.py, tests/api/test_config_reading.py#config_app
- **Decisions:** D-09
- **Pins:** tests/api/test_config_reading.py, tests/api/test_push_config_reading.py, tests/gates/test_openapi_snapshot.py
- **Action:** Add one member to `FieldReading` holding the setting's choices as the daemon's `/config` form lists them: each choice's value and label, in the form's order, for every field whose form carries a select of the field's name; a field the form carries no select for has no choices (an empty list or null, the executor's call, the same on every path; `docs/spec/testing.md` rule 17). Values stay in the form's domain and are never translated to an Engine index. Planner's choice for freshness: the choices follow the same evidence as the field's File value from that form (retained until a fresh read replaces it), not the stricter current-only rule limits use, so a list never empties during the post-restart refresh (`docs/spec/api.md` "Field readings"). Whether the register names each field's choices source or the composer reads the config form by field name is the executor's call; the matrix form is not a source here. Regenerate `docs/spec/openapi.json` with `scripts/gates/check_openapi.py --write`. Tests first, red against the unchanged code: over each committed real `/config` form (6.0.4 and 6.2.1), `backend`, `sdm_conversion`, `integrator` and `pcm_conversion` carry exactly the form's options in order (6.2.1: 3, 8 and 14 for the last three), and a field with no select carries none. `SETTING_KEYS` and any key-set pin in the push test move with this member; the report names them. Run `filepawl accept` without asking if filepawl prints it.
- **Verify:** `scripts/gate.sh .venv/bin/pytest tests/core/test_field_choices.py tests/api/test_config_reading.py tests/api/test_push_config_reading.py -q` prints `exit=0`, and the new choice tests run against the pre-change `hqptuner/` fail. `scripts/gate.sh .venv/bin/python scripts/gates/check_openapi.py` prints `exit=0` and the `FieldReading` schema in `docs/spec/openapi.json` names the new member. `scripts/gate.sh make check` prints `exit=0`. Testing scope: the outcome is the form's list riding on each reading; four selects over two real forms plus one no-select case are sufficient; the order case is the one a sorted or deduplicated implementation would fail; testing stops there.

### Task 2: `/api/config` names every setting it does not serve

- **Files:** hqptuner/core/fieldreadings.py, hqptuner/core/fieldvalues.py, hqptuner/fields/register.py, docs/spec/openapi.json, tests/core/test_field_unread.py, tests/api/test_config_reading.py, tests/api/test_push_config_reading.py, .filepawl.toml
- **Reads:** hqptuner/core/fieldreadings.py#config_reading, hqptuner/core/fieldreadings.py#Reading, hqptuner/core/fieldvalues.py#bounds_of, hqptuner/static/store/ui/backends.js#fieldOf, scripts/gates/check_control_catalog.py#load_tables, hqptuner/static/components/faceplate/drawers/output.js#OUTPUT_DRAWER
- **Decisions:** D-06, D-07, D-08
- **Pins:** tests/api/test_config_reading.py, tests/api/test_push_config_reading.py, tests/gates/test_openapi_snapshot.py
- **Action:** Give the `/api/config` response a list apart from `fields` naming each readable register setting `config_reading` leaves out of `fields`, each with a reason (D-07). The reasons are stable wire codes, documented in Task 3, telling apart at least: the limits' source has not been read or is not current; the source was read but gives no complete limits; no daemon source is known (today `nblocks`, `cuda_dev`, `cuda_cdev`, which keep being read on `/api/engine` untouched, D-08). A served field keeps meaning read: nothing moves into `fields` with empty limits. A backend's settings (the device, bits, period, offset, DSD and IPv6 rows of `alsa`, `network`, `asio`, `wasapi`, as `hqptuner/static/store/ui/backends.js` maps prefixes) are not named while the current config form's `backend` select does not list that backend, ALSA included, and are not named before any config form is read (planner's choice: no backend counts as carried until a form says so) (D-06). Regenerate `docs/spec/openapi.json`. Tests first, red against Task 1's commit: (a) over each committed real form, `nblocks` and `volume` (no `VolumeRange` step) are named with their reasons and `channels` is not named; (b) over a real form with the `alsa` option and every `alsa_*` input removed and the backend set to `combo`, no `alsa_*` setting is served or named, while over the unmodified form the ASIO and WASAPI rows are not named; (c) AC5: every drawer row key of the page whose reading comes from `/api/config`, its field read from the page's own catalog the way `load_tables` in `scripts/gates/check_control_catalog.py` loads it through node (the hardware and speakers lanes excluded, rows of a backend the form does not list excluded), is either in `fields` or named, over each committed real form. Run `filepawl accept` without asking if filepawl prints it.
- **Verify:** `scripts/gate.sh .venv/bin/pytest tests/core/test_field_unread.py tests/api/test_config_reading.py tests/api/test_push_config_reading.py -q` prints `exit=0`; (a), (b) and (c) run against Task 1's `hqptuner/` fail, (c) on the settings the response drops unnamed. `scripts/gate.sh .venv/bin/python scripts/gates/check_openapi.py` prints `exit=0`. `scripts/gate.sh make check` prints `exit=0`, then `bash .claude/task-check.sh` rebuilds `hqptuner:dev` and health-checks `:8090` (say first that the rebuild holds cores for minutes). Testing scope: outcomes are naming with a reason, the backend exclusion both ways, and the page-wide sweep; the sweep over two real forms is the AC5 evidence and testing stops there, with no per-reason permutation beyond the three codes.

### Task 3: The API and faceplate specs state the new contract

- **Files:** docs/spec/api.md, docs/spec/faceplate.md
- **Reads:** docs/spec/api.md, docs/spec/faceplate.md, hqptuner/core/fieldreadings.py#FieldReading, hqptuner/fields/register.py#_bounds
- **Decisions:** D-01, D-02, D-03, D-05, D-07, D-09
- **Action:** In `docs/spec/api.md` "Field readings", add the choices member to the `FieldReading` block and say what it holds and in which domain (Task 1); add the unread list to the response shape and say what it names, its reasons and the backend rule (Task 2); replace the sentence "Numeric fields always have `min`, `max` and `step`; only nonnumeric fields have null bounds" and its neighbors so they say that a limit the form gives always wins, that the register states a step or a min and max for named fields where the form gives none, and that a numeric field with neither is not served but named (D-05). In `docs/spec/faceplate.md` "Controls (all)", amend "and no client default stands in for one" so it allows the server-stated limits of D-03 while still forbidding a client default (D-03). Keep each paragraph one soft-wrapped line, no em dashes, no decision archaeology. This is spec text, not user-facing copy.
- **Verify:** `scripts/gate.sh .venv/bin/python scripts/gates/check_docs.py .` prints `exit=0`; `.venv/bin/python .claude/hooks/md-softwrap.py --check docs/spec/api.md docs/spec/faceplate.md` exits 0; `grep -n "only nonnumeric fields have null bounds" docs/spec/api.md` prints nothing; `grep -n "no client default stands in for one" docs/spec/faceplate.md` prints nothing. Testing scope: docs only, the docs gates are the check.

## Notes

- Caller-side delta: `config_reading` has two callers (`current_config` in `hqptuner/api/routes/config.py`, unchanged, and the tests); no route signature changes.
- Recalled `fieldreadings.py:74-78` evidence (D-07, phases/10/CONTEXT.md) is the drop site Task 2 turns into a named entry.
- The page reads neither new member until Plan 3; no page text is added (D-07).
