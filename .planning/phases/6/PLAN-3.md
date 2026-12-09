---
phase: 6
plan: 3
depends_on: [1]
requirements: []
files:
  - tests/matrix/test_ringlimit_survival.py
---

# Phase 6: IIR to FIR ringing limit survives - Plan 3: Every HQPTuner write that touches the matrix keeps ringlimit

## Goal

The HQPlayer 6.3 matrix setting for the maximum pre-ringing time of IIR to FIR conversion is never lost to an HQPTuner write. This plan proves it, path by path: each write HQPTuner makes to the live `<matrix>` keeps a `ringlimit` that is there and adds none that is not.

## Must be true when done

- With `ringlimit` set on the live `<matrix>`, applying a change to another matrix setting (enabled, engine, Expand HF or IIR to FIR) leaves `ringlimit` at the same value; with none set, the same apply adds none.
- With `ringlimit` set, applying a pipeline edit leaves it at the same value; with none set, the pipeline edit adds none.
- With `ringlimit` set, applying a post-processing edit (a `<post_process>` plugin setting) leaves it at the same value; with none set, the edit adds none.
- With `ringlimit` set and a saved matrix profile running, an apply that materializes that profile into the live `<matrix>` leaves `ringlimit` at the same value; with none set, the materialized matrix carries none.
- Switching a matrix profile writes no config at all (4321 `MatrixSetProfile`, `hqptuner/lanes/matrixlane.py`), so its config write is the materialize of the next apply, covered above.

## Context

- D-06: settings writes edit one attribute in place through `xmledit.set_attr`; the pipeline, post-process and profile-materialize writes edit only the `<matrix>` body (`matrixconf.replace_pipelines`, `xmledit.edit_plugin`, `matrixconf.materialize_profile`); no path POSTs the daemon's `/matrix` form. "Tests prove each path." AC3 and AC4 list the paths: another matrix setting, a pipeline edit, a post-processing edit, switching or materializing a matrix profile.
- D-07: Plan 1 Task 1's fake daemon adopts `ringlimit` from the uploaded live `<matrix>` and clears it when the upload has none, and its `/backup` renders it only when set; Plan 1 Task 2's `matrix_ringlimit` reads it back through `presetconf.read_config` and `fileconfig.load_file_config`. Both are available to these tests.
- D-09: saved `<matrix_profile>` elements are out of scope. Materialize copies a profile's rows and chain into the live `<matrix>`; what is proven here is the live element's own `ringlimit`, never a profile's.
- D-11 and `docs/testing.md`: one assertion per test, lowest lane that observes the behavior (rule 15), behavior over implementation (rule 1), no wall-clock waits (rule 7). These are characterization tests: today's writers already keep the attribute (`presetconf.apply_edits` on `<matrix enabled="1" ringlimit="2.5">` with a `matrix_engine` edit returns `<matrix engine="1" enabled="1" ringlimit="2.5">`), so there is no pre-change state for them to fail against. Rule 8's own clause covers them: "Tests with no pre-change state to fail against — characterization of existing behavior, tests accompanying a pure refactor — are exempt, and the exemption is stated in the hand-back rather than assumed silently; mutation testing (below) covers those over time." No red run is made for them and nothing in `hqptuner/` is edited, even temporarily; each task's hand-back states that rule 8 characterization clause for its tests. Rule 10 still binds their design: each assertion pins the `ringlimit` value or its absence, so a writer that dropped, rewrote or invented the attribute would fail it.
- All four tasks write `tests/matrix/test_ringlimit_survival.py`, in order; each adds its own path's tests and changes none another task wrote.

## Tasks

### Task 1: A change to another matrix setting keeps ringlimit

- **Files:** tests/matrix/test_ringlimit_survival.py
- **Reads:** hqptuner/conf/presetconf.py#apply_edits, hqptuner/conf/presetconf.py#_route, hqptuner/conf/xmledit.py#edit_element, hqptuner/conf/xmledit.py#set_attr, tests/apply/test_pipeline_apply.py#applied_rows, tests/support/fake_config_xml.py#_adopt_matrix, docs/testing.md#Core rules
- **Decisions:** D-06, D-07, D-11
- **Pins:** tests/apply/test_absent_targets.py, tests/matrix/test_anchored_patterns.py
- **Action:** Create `tests/matrix/test_ringlimit_survival.py` with a module docstring saying what the file proves (each HQPTuner write that touches the live `<matrix>` keeps `ringlimit`, and adds none to a matrix without it) and add the tests for the settings path. Behaviors, one result each: (1) with `ringlimit` at a value on the live `<matrix>`, applying a change to another matrix attribute leaves `ringlimit` at that value; (2) with no `ringlimit`, the same apply leaves the matrix with none. The settings path is one code path for all four matrix attributes (`_route` to `edit_element` to `set_attr`), so a single attribute exercises it; parametrizing across all four is the test writer's call, not a requirement. The unit, the lane and the values are the test writer's: `presetconf.apply_edits` observes the path as a pure function; the fake daemon with `http_manager.applyops.apply` observes it end to end through the restore lane. Use a `ringlimit` value no default produces, a fractional one such as the 0.001 step allows. These are characterization tests under rule 8's characterization clause (Context): no red run, and no edit to `hqptuner/`. The commit carries the test file only.
- **Verify:**
  - `cd /home/atom/dev/hqptuner && scripts/gate.sh .venv/bin/pytest tests/matrix/test_ringlimit_survival.py -q` exits 0.
  - The hand-back states the rule 8 characterization clause for these tests, and `git diff --stat HEAD -- hqptuner/` is empty.
  - `cd /home/atom/dev/hqptuner && scripts/gate.sh make check` exits 0, with `git diff --stat HEAD -- tests/` listing only `tests/matrix/test_ringlimit_survival.py`.
  - Testing scope: outcomes are "kept when set" and "none added when absent" for this path. Not covered today: no test sets `ringlimit` at all. The bare-config write of each matrix attribute is covered by `test_absent_targets.py` and is not repeated. Smallest addition: the two tests. Evidence is the green run with each assertion pinning the value or its absence (rule 10). Testing stops there.

### Task 2: A pipeline edit keeps ringlimit

- **Files:** tests/matrix/test_ringlimit_survival.py
- **Reads:** hqptuner/conf/matrixconf.py#replace_pipelines, hqptuner/conf/matrixconf.py#_replace_pipelines_here, hqptuner/conf/xmledit.py#ensure_body, tests/apply/test_pipeline_apply.py#rows_json
- **Decisions:** D-06, D-07, D-11
- **Pins:** tests/apply/test_pipeline_apply.py, tests/matrix/test_matrix_apply.py
- **Action:** Add the pipeline path's tests to `tests/matrix/test_ringlimit_survival.py`. Behaviors, one result each: (1) with `ringlimit` at a value on the live `<matrix>`, applying a staged `matrix_pipelines` edit leaves `ringlimit` at that value; (2) with no `ringlimit`, the same apply leaves the matrix with none. A pipeline edit rewrites the `<matrix>` body and, on a config whose matrix has no body, expands a self-closing `<matrix .../>` through `ensure_body`; whether to add a case for that self-closing start is the test writer's call. Lane and values as in Task 1; `tests/apply/test_pipeline_apply.py` shows the row JSON shape. Characterization under rule 8's clause, as in Task 1: no red run, no edit to `hqptuner/`.
- **Verify:**
  - `cd /home/atom/dev/hqptuner && scripts/gate.sh .venv/bin/pytest tests/matrix/test_ringlimit_survival.py -q` exits 0.
  - The hand-back states the rule 8 characterization clause for these tests, and `git diff --stat HEAD -- hqptuner/` is empty.
  - `cd /home/atom/dev/hqptuner && scripts/gate.sh make check` exits 0, and `git diff HEAD -- tests/matrix/test_ringlimit_survival.py` shows only added lines.
  - Testing scope: outcomes are "kept when set" and "none added when absent" for the pipeline path. Row content round-tripping is covered by `test_pipeline_apply.py` and is not repeated. Testing stops at those tests.

### Task 3: A post-processing edit keeps ringlimit

- **Files:** tests/matrix/test_ringlimit_survival.py
- **Reads:** hqptuner/conf/xmledit.py#edit_plugin, hqptuner/conf/xmledit.py#ensure_plugin, hqptuner/conf/presetconf.py#_route
- **Decisions:** D-06, D-07, D-11
- **Pins:** tests/apply/test_absent_targets.py, tests/matrix/test_profile_post_process.py
- **Action:** Add the post-processing path's tests to `tests/matrix/test_ringlimit_survival.py`. Behaviors, one result each: (1) with `ringlimit` at a value on the live `<matrix>`, applying a change to a `<post_process>` plugin setting (any `PLUGIN_MAP` field) leaves `ringlimit` at that value; (2) with no `ringlimit`, the same apply leaves the matrix with none. A plugin edit can create `<post_process>` inside `<matrix>` when the config has none, through `ensure_plugin`; whether to add a case starting from a matrix with no chain is the test writer's call. Lane and values as in Task 1. Characterization under rule 8's clause, as in Task 1: no red run, no edit to `hqptuner/`.
- **Verify:**
  - `cd /home/atom/dev/hqptuner && scripts/gate.sh .venv/bin/pytest tests/matrix/test_ringlimit_survival.py -q` exits 0.
  - The hand-back states the rule 8 characterization clause for these tests, and `git diff --stat HEAD -- hqptuner/` is empty.
  - `cd /home/atom/dev/hqptuner && scripts/gate.sh make check` exits 0, and `git diff HEAD -- tests/matrix/test_ringlimit_survival.py` shows only added lines.
  - Testing scope: outcomes are "kept when set" and "none added when absent" for the plugin path. Plugin placement is covered by `test_absent_targets.py`. Testing stops at those tests.

### Task 4: Materializing a running matrix profile keeps ringlimit

- **Files:** tests/matrix/test_ringlimit_survival.py
- **Reads:** hqptuner/conf/presetconf.py#apply_edits, hqptuner/conf/presetconf.py#_profile_to_materialize, hqptuner/conf/matrixconf.py#materialize_profile, hqptuner/conf/matrixconf.py#_replace_post_process, hqptuner/conf/matrixprofiles.py#backfill_profile_chains, hqptuner/lanes/http/restore.py#_restore_once, hqptuner/lanes/matrixlane.py#switch_profile, tests/apply/test_profile_materialize_lane.py#running_profile, tests/apply/test_profile_materialize_lane.py#with_night
- **Decisions:** D-06, D-07, D-09, D-11
- **Pins:** tests/apply/test_profile_materialize_lane.py, tests/matrix/test_profile_materialize.py, tests/matrix/test_profile_backfill.py
- **Action:** Add the profile path's tests to `tests/matrix/test_ringlimit_survival.py`. A profile switch is a live 4321 `MatrixSetProfile` and writes no config (`hqptuner/lanes/matrixlane.py`); the config write it leads to is the next apply, which materializes the running profile's rows and chain into the live `<matrix>` (`apply_edits` with `profile`, reached from the restore lane through `_restore_once`). Behaviors, one result each: (1) with `ringlimit` at a value on the live `<matrix>` and a saved profile running whose rows and chain differ from the live ones, an apply leaves the live `ringlimit` at that value; (2) with no `ringlimit` on the live `<matrix>`, the same apply leaves the matrix with none. The saved profile carries no `ringlimit` in either case: D-09 keeps `<matrix_profile>` out of scope, and a profile carrying one would test what materialize does with a profile's attribute, which no decision rules on. Lane and values as in Task 1; `tests/apply/test_profile_materialize_lane.py` shows the two-fake setup with the running profile reported over 4321, and `presetconf.apply_edits` with its `profile` argument observes the same write as a pure function. Characterization under rule 8's clause, as in Task 1: no red run, no edit to `hqptuner/`.
- **Verify:**
  - `cd /home/atom/dev/hqptuner && scripts/gate.sh .venv/bin/pytest tests/matrix/test_ringlimit_survival.py -q` exits 0.
  - The hand-back states the rule 8 characterization clause for these tests, and `git diff --stat HEAD -- hqptuner/` is empty.
  - `cd /home/atom/dev/hqptuner && scripts/gate.sh make check` exits 0, and `git diff HEAD -- tests/matrix/test_ringlimit_survival.py` shows only added lines.
  - Testing scope: outcomes are "kept when set" and "none added when absent" across a materialize. That the profile's rows and chain go live is covered by `test_profile_materialize_lane.py` and `test_profile_materialize.py`. No test of the switch itself: it writes no config. Testing stops at those tests.

## Notes

- The flagged assumption that HQPlayer 6.3 may write `ringlimit` on saved `<matrix_profile>` elements, and may apply it on a `MatrixSetProfile` switch, stays unsettled (CONTEXT "Flagged assumptions", marked unclear). D-09 puts profiles out of scope, so these tests fix only the live `<matrix>`'s own attribute and build no profile carrying one.
