---
phase: 6
plan: 1
requirements: []
files:
  - tests/support/fake_config_xml.py
  - hqptuner/conf/presetconf.py
  - tests/matrix/test_ringlimit_field.py
  - tests/live/test_live_forms.py
---

# Phase 6: IIR to FIR ringing limit survives - Plan 1: HQPTuner reads and writes ringlimit on the live matrix

## Goal

The HQPlayer 6.3 matrix setting for the maximum pre-ringing time of IIR to FIR conversion is never lost to an HQPTuner write. This plan gives HQPTuner's write lane and its config reader the `ringlimit` attribute of the live `<matrix>` element, and teaches the fake daemon to carry it, so the control (Plan 2) and the survival proofs (Plan 3) have a backend to stand on.

## Must be true when done

- With `<matrix ringlimit="X">` in HQPlayer's config, HQPTuner's view of the running config (the `file` half of `/api/config`, read through `presetconf.read_config`) carries `matrix_ringlimit` at X; with no `ringlimit` there, it carries no `matrix_ringlimit` at all.
- Staging `matrix_ringlimit` at a value and applying it writes `ringlimit` with that value onto the live `<matrix>` element of the config HQPTuner restores, and leaves every other attribute of that element as it was.
- The fake daemon's `/backup` carries `ringlimit` on `<matrix>` exactly when its last adopted config did, so a writer that drops or invents the attribute shows up as a failed readback.
- The live form canary (`tests/live/test_live_forms.py`) finds HQPlayer 6.3's `ringlimit` form field under the write path's `matrix_ringlimit` name.

## Context

- D-02: the setting is `ringlimit` on the live `<matrix>` element, beside `enabled`, `engine`, `expand_hf` and `iir2fir`. D-03: the write-lane key is `matrix_ringlimit` in `presetconf.FIELD_MAP`, mapped to (`matrix`, `ringlimit`). D-04: absent from the config means absent from HQPTuner's reading, and HQPTuner writes none until the user sets a value.
- D-07: the fake daemon adopts `ringlimit` on restore and renders it only when set; its 6.0.x baseline otherwise stays, so the fake's `/matrix` page gains no `ringlimit` field and nothing else in its rendered config changes.
- `tests/support/fake_http.py` is at 799 lines against the 800-line test-file cap (`[tool.filepawl.length] cap_tests`). This plan leaves it untouched: the fake's state needs no new default key when the absent case is read as absent.
- `tests/apply` and `tests/js/store` sit at the 30-file test directory cap; new Python tests go in `tests/matrix`.
- Out of scope: saved `<matrix_profile>` elements (D-09), presets (D-08), any version gate (D-01), the control and its copy (Plan 2), the survival proofs (Plan 3), the changelog (Plan 4).

## Tasks

### Task 1: The fake daemon carries ringlimit on its matrix

- **Files:** tests/support/fake_config_xml.py
- **Reads:** tests/support/fake_config_xml.py#cfg_xml, tests/support/fake_config_xml.py#_adopt_matrix, tests/support/fake_config_xml.py#elem_attr, tests/support/fake_http.py#state, tests/support/fake_http.py#_matrix_render
- **Decisions:** D-02, D-04, D-07
- **Pins:** tests/apply/test_pipeline_apply.py, tests/apply/test_profile_materialize_lane.py, tests/matrix/test_matrix_apply.py
- **Action:** Make the fake hqplayerd's config file carry the ringing limit the way HQPlayer 6.3 does. `cfg_xml` renders a `ringlimit="..."` attribute on the live `<matrix>` open tag only while the fake's state holds a value for it, and renders no `ringlimit` at all otherwise, which is the fresh state's case. `_adopt_matrix` takes the uploaded live `<matrix>`'s `ringlimit` when the uploaded config has one, and clears the fake's value when the uploaded live `<matrix>` has none. That second half deliberately differs from how the fake adopts `engine`, `expand_hf` and `iir2fir` (kept when absent): a real daemon booting a file with no `ringlimit` runs with none, and a fake that kept the old value would hide a writer that dropped the attribute, which is exactly the defect Plan 3's survival tests exist to catch (D-07: "so a survival test goes red for the right reason"). Read the uploaded value independently of `presetconf`, with the module's own `elem_attr` style, so a wrong mapping in the writer cannot be laundered by a matching fake-side transform. Read the value from the state with a lookup that treats a missing key as unset, so `tests/support/fake_http.py` (799 of 800 lines) needs no new default in `state()`. Do not add a `ringlimit` field to the fake's `/matrix` page and change nothing else the fake renders: D-07 keeps its 6.0.x baseline. Update the module docstring or the `<matrix>` render comment only where it would otherwise misdescribe what the fake now renders. Run `filepawl check` on the file and run `filepawl accept` whenever it prints it.
- **Verify:**
  - `cd /home/atom/dev/hqptuner && PYTHONPATH=tests/support .venv/bin/python -c 'from fake_http import state; from fake_config_xml import cfg_xml, adopt_cfg; st = state(); base = cfg_xml(st); up = base.replace(b"<matrix ", b"<matrix ringlimit=\"2.5\" ", 1); adopt_cfg(st, up); a = b"ringlimit=\"2.5\"" in cfg_xml(st); adopt_cfg(st, base); print("fresh-absent", b"ringlimit" not in base, "adopted", a, "cleared", b"ringlimit" not in cfg_xml(st))'` prints `fresh-absent True adopted True cleared True`. On the tree before this task it prints `fresh-absent True adopted False cleared True`.
  - `cd /home/atom/dev/hqptuner && scripts/gate.sh make check` exits 0 with no existing test edited (`git diff --stat HEAD -- tests/` lists only `tests/support/fake_config_xml.py`).
  - Testing scope: this is test support, not product behavior; its proof is the readback above and the whole offline suite staying green, which shows the fresh state renders the same config as before. No test of the fake itself is added: Plan 3's survival tests are its consumers and are what would go red on a fake that kept a dropped value.

### Task 2: matrix_ringlimit is a FIELD_MAP field on the live matrix

- **Files:** hqptuner/conf/presetconf.py, tests/matrix/test_ringlimit_field.py
- **Reads:** hqptuner/conf/presetconf.py#read_config, hqptuner/conf/presetconf.py#_route, hqptuner/conf/presetconf.py#check_choices, hqptuner/conf/xmledit.py#set_attr, hqptuner/conf/xmledit.py#edit_element, tests/apply/test_absent_targets.py#test_a_setting_lands_on_a_config_that_never_carried_its_element, tests/apply/test_pipeline_apply.py#applied_rows, tests/apply/test_pipeline_apply.py#test_invalid_gain_is_refused_before_any_write, tests/support/fixtures_clients.py#http_client, hqptuner/api/routes/apply.py#_apply_staged, hqptuner/api/routes/pending.py#stage, docs/testing.md#Core rules
- **Decisions:** D-02, D-03, D-04, D-11
- **Pins:** tests/apply/test_absent_targets.py, tests/apply/test_form_parse.py, tests/live/test_live_forms.py
- **Action:** Write the tests first in `tests/matrix/test_ringlimit_field.py` and run them red against the unchanged `presetconf`; the red must be an assertion failure on every new test, never a collection, import or uncaught-exception error (`docs/testing.md` rule 8). The behaviors the owner wants, one result each: (1) HQPlayer's config carrying `ringlimit` on its live `<matrix>` reads back in HQPTuner's file view of the config as `matrix_ringlimit` at that value; (2) a config with no `ringlimit` reads back with no `matrix_ringlimit`; (3) applying a staged `matrix_ringlimit` lands `ringlimit` at that value on the live `<matrix>` of the config the daemon ends up running. The unit, the lane (rule 15) and every value are the test writer's for (1) and (2); `presetconf.read_config` observes both as a pure function and fails on an assertion before the change, since it reads no `matrix_ringlimit`. Behavior (3) is bound to one observation: it goes through the HTTP API against the fake daemon from Task 1 (the `http_client` fixture: stage `matrix_ringlimit` with `POST /api/config/stage`, apply with `POST /api/config/apply`), and its assertion is on the running config read back afterwards (`fileconfig.load_file_config`, or the `file` half of `GET /api/config`), the pattern of `tests/apply/test_pipeline_apply.py`. Neither `presetconf.apply_edits` nor a direct `http_manager.applyops.apply` call may be the test for (3): before the change both raise `UnknownFieldError` (a `GroundingError`) out of `_route`, an uncaught exception that proves no bite. The API lane turns that same refusal into a 4xx through `_apply_staged`, so before the change the test reaches its readback and fails on the assertion that `ringlimit` is not there. Pick values no default in the fake or the fixtures produces, so a pass cannot come from a default. Then add the entry `"matrix_ringlimit": ("matrix", "ringlimit")` to `FIELD_MAP` directly after `matrix_iir2fir`, inside the matrix block whose comment already describes these attributes. Nothing else in `presetconf` changes: `_route` then writes the value through `edit_element`, which edits the one attribute in place through `set_attr`; `read_config` then reads it and omits it when absent; `MATRIX_PAGE_NAME` then maps it to the `/matrix` page's bare `ringlimit`, and `check_choices` refuses nothing for it because a number input offers no choices and a 6.2 page that lacks the field yields no control. Add no range check on the server: D-03 bounds the control, and a second check beside it is not in any decision. `tests/apply/test_absent_targets.py` is parametrized off `FIELD_MAP` and picks the new field up with no edit; edit no existing test (D-11). `presetconf.py` is at 421 lines, past the 400-line watch line: run `filepawl check` and run `filepawl accept` whenever it prints it.
- **Verify:**
  - `cd /home/atom/dev/hqptuner && .venv/bin/python -c 'from hqptuner.conf import presetconf as p; x = b"<hqplayerd><engine><matrix enabled=\"1\" ringlimit=\"2.5\"></matrix></engine></hqplayerd>"; y = p.apply_edits(b"<hqplayerd><engine><matrix enabled=\"1\" iir2fir=\"2\"></matrix></engine></hqplayerd>", {"matrix_ringlimit": "0.25"}); print(p.read_config(x).get("matrix_ringlimit"), p.read_config(y).get("matrix_ringlimit"), p.read_config(y).get("matrix_iir2fir"))'` prints `2.5 0.25 2`. Before this task the command raises on the unknown field `matrix_ringlimit` instead of printing.
  - Bite: with `hqptuner/conf/presetconf.py` restored to HEAD and the new test file kept, `scripts/gate.sh .venv/bin/pytest tests/matrix/test_ringlimit_field.py -q` fails, every new test on an assertion.
  - `cd /home/atom/dev/hqptuner && scripts/gate.sh make check` exits 0, and `scripts/gate.sh .venv/bin/pytest tests/apply/test_absent_targets.py -q -k matrix_ringlimit` reports the generated case passing.
  - `git diff --stat HEAD -- tests/` lists only `tests/matrix/test_ringlimit_field.py`.
  - Testing scope: outcomes are "present reads back at its value", "absent reads back absent" and "a staged value is written onto the live matrix". None is covered today; the bare-config write is covered for free by the `FIELD_MAP`-driven `test_absent_targets.py`. Smallest addition: one test per outcome, (1) and (2) at the lowest lane that observes them, (3) at the API lane, the lowest whose red run is an assertion. Sufficient evidence is the red-then-green run and `make check` green. Testing stops there: survival across other writes is Plan 3's, the control is Plan 2's, and no range or format check is added because no decision asks for one.

### Task 3: The live form canary knows the ringlimit form field

- **Files:** tests/live/test_live_forms.py
- **Reads:** tests/live/test_live_forms.py#live_field_names, tests/live/test_live_forms.py#test_live_form_still_carries_the_field
- **Decisions:** D-02, D-03
- **Pins:** tests/live/test_live_forms.py
- **Action:** `CATALOG_FIELDS` is derived from `presetconf.FIELD_MAP`, so after Task 2 it holds `matrix_ringlimit`, while `live_field_names` prefixes a `/matrix` field with `matrix_` only when its bare name is in `MATRIX_GLOBALS`. HQPlayer 6.3's `/matrix` page names the field `ringlimit` (D-02), so the canary would report the field missing from the running daemon's forms when it is there. Add `"ringlimit"` to `MATRIX_GLOBALS` and correct the comment above it, which counts the `/matrix` page's global controls as four. This is the namespace normalizer the canary uses for every matrix global, grown by the global D-03 adds; no assertion, parametrization or other name changes. The canary only GETs `/config`, `/matrix` and `/speakers` and writes nothing to hqplayerd. Credentials come from `hqpcreds`, sourced, never printed.
- **Verify:**
  - `cd /home/atom/dev/hqptuner && set -a && source hqpcreds && set +a && scripts/gate.sh .venv/bin/pytest -m live tests/live/test_live_forms.py -q -k matrix_ringlimit` exits 0 with one test passed against the running hqplayerd 6.3. After Task 2 and before this task the same command fails on `assert field in live_field_names`.
  - `git diff HEAD -- tests/live/test_live_forms.py` shows the added `"ringlimit"` member and the comment correction, and nothing else.
  - `cd /home/atom/dev/hqptuner && scripts/gate.sh make check` exits 0.
  - Testing scope: the outcome is "the canary checks the new field against the running daemon". The canary's own test already covers it once its namespace knows the name; nothing is added. Evidence is the one live case passing.

## Notes

- The pin edit in Task 3 changes a test file. It grows the canary's name normalizer by the global D-03 adds, which is the change that test file is shaped to take; it is not an assertion edited to pass. The return marker raises it for the owner alongside AC6's "existing tests unedited".
- The Verify one-liners read plain dicts with `.get` and subscripting, never attribute access: phase 4's Plan 3 Task 1 Verify broke on attribute access to a TypedDict (`.planning/phases/4/SUMMARY.md`, phase 4).
