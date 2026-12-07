---
phase: 4
plan: 2
depends_on: [1]
requirements: []
files:
  - tests/support/fake_control.py
  - tests/live/test_live_presets.py
  - tests/live/test_live_presets_hf_filter.py
  - tests/apply/test_live_snapshot.py
  - hqptuner/lanes/live/snapshot.py
  - hqptuner/api/routes/livepreset.py
  - docs/architecture.md
---

# Phase 4: HF filters from HQPlayer 6.3 - Plan 2: Live snapshots leave the HF filter alone

## Goal

On HQPlayer 6.3.0 the HF filter choices work with the engine's new filter list. A live snapshot no longer carries an HF filter that a 6.3 list could misread.

## Must be true when done

- A live snapshot taken with any HF filter engaged, as the save popover lists it and as the store keeps it, holds no HF filter.
- Applying a live snapshot saved before this change, one that carries `junk_filter`, leaves the engaged HF filter where it was. Every other setting in it applies as before.
- The fake control daemon can serve the 6.3 HF list: names with spaces, positions that differ from values. Its built-in list and its `_junk_filters` knob behave as before.
- The live-preset tests that used `junk_filter` as their good sibling still prove all-or-nothing refusal and the legacy `rate` drop, through a setting the lane still applies.

## Context

- Locked: D-01 (snapshots drop the HF filter; a pre-change record's `junk_filter` is ignored on apply, never re-resolved by name), D-08 (6.3 list in the fake), D-09 (tests-first, red at HEAD; tests that pin 6.2 behavior are never edited to pass).
- `hqptuner/lanes/live/snapshot.py` builds `_SNAPSHOT_FIELDS` from `ROUTABLE` and `LIVE_ONLY`. `LIVE_ONLY` holds `junk_filter` alone. `hqptuner/api/routes/livepreset.py` `apply_live_preset` already drops a legacy `rate` field the same way this plan drops `junk_filter`.
- Out of scope: config presets (they cannot hold the HF filter), any change to what the device-rescan replay does (`hqptuner/lanes/rescan.py`, which replays the engine's own state; Task 3 touches it only to keep it unchanged), the LIVE lane's own `junk_filter` write, auto-pilot and its `autopilot` record key.

## Tasks

### Task 1: The fake daemon serves a 6.3 HF filter list

- **Files:** tests/support/fake_control.py
- **Reads:** tests/support/fake_control.py#_junk_filters, tests/support/fake_control.py#_JUNK_FILTERS, tests/support/fake_control.py#DEFAULTS
- **Pins:** tests/live/test_background_writes_wait.py
- **Action:** Add the 6.3 HF list as a table in the fake: eleven `(index, name, value)` rows matching Plan 1 Task 1. A test selects it through an underscore state knob, the same way `_junk_filters` selects a named list. `_junk_filters` splits on spaces, so it cannot carry `18k lp`, and it numbers values after positions, so it cannot model 6.3. Choose the knob's name and shape yourself and document it beside `_junk_filters` in `DEFAULTS`. Keep the built-in `_JUNK_FILTERS` the default, and keep the `_junk_filters` knob's behavior unchanged: existing tests depend on both. The fake answers from the table, never by computing values (`docs/testing.md` rule 13). `SetJunkFilter` keeps storing the number it is sent, which models the position reading Plan 1 settled.
- **Verify:** With `PYTHONPATH=.:tests/support`, call `fake_control.handle("<GetJunkFilters/>", state)` from `.venv/bin/python -c`, where `state` is `DEFAULTS` with the new knob set. The answer carries eleven `JunkFiltersItem` elements, one of them `index="3" name="20k lp" value="1"`. Today no knob produces that. The same call on plain `DEFAULTS` still answers the three built-in items. `scripts/gate.sh .venv/bin/pytest -m "not live" -q` is green. Testing scope: test support is proven by the tests that use it (Tasks 3 and 4). The direct `handle` call is this task's evidence. No test of the fake itself.

### Task 2: The live-preset sibling tests use adaptive volume instead of the HF filter

- **Files:** tests/live/test_live_presets.py
- **Reads:** tests/live/test_live_presets.py#_STALE, tests/live/test_live_presets.py#test_a_stored_rate_is_ignored_and_the_rest_of_the_preset_applies, hqptuner/lanes/live/routing.py#DIRECT
- **Pins:** tests/live/test_live_presets.py
- **Action:** Three tests use `junk_filter` "1" as the setting that should apply beside another: `test_a_refused_preset_applies_none_of_its_good_settings` (via `_STALE`), `test_a_stale_stored_id_*` and `test_a_stored_rate_is_ignored_and_the_rest_of_the_preset_applies`. Task 4 makes apply ignore `junk_filter`. The first test would then pass whatever the lane did, and the last would go red, for a reason unrelated to the behavior each one pins. Move the sibling to `adaptive_volume` "1", a `DIRECT` live field the fake reports as `State` `adaptive` (default "0"). Change the two assertions from `filter_junk` to `adaptive` with the same expected values: "0" for the refused preset and "1" for the legacy-rate preset. Rewrite the comment above `_STALE` to name the new sibling. Each test keeps asserting the same behavior, so this changes their vehicle, not their claim. The work happens before the behavior change, so each test stays green across it. It is not an edit to make a red test pass.
- **Verify:** `grep -c junk tests/live/test_live_presets.py` prints 0. Today it prints at least 4. `scripts/gate.sh .venv/bin/pytest tests/live/test_live_presets.py -q` is green. Testing scope: these are characterization tests, green before and after, so no red run applies. Say that in the hand-back. To check that they still bite, temporarily drop `adaptive_volume` from `routing.DIRECT` and confirm the legacy-rate test goes red. Do not commit that change.

### Task 3: A live snapshot holds no HF filter

- **Files:** hqptuner/lanes/live/snapshot.py, hqptuner/lanes/rescan.py, tests/apply/test_live_snapshot.py, tests/presets/test_rescan_replay.py, docs/architecture.md
- **Reads:** hqptuner/lanes/live/snapshot.py#_SNAPSHOT_FIELDS, hqptuner/lanes/live/snapshot.py#_SNAPSHOT_VALUE, hqptuner/lanes/live/snapshot.py#live_snapshot, docs/architecture.md#5.3 Live snapshots are a separate store, hqptuner/lanes/rescan.py#snapshot, hqptuner/lanes/rescan.py#_moved, tests/presets/test_rescan_replay.py
- **Decisions:** D-01, D-09
- **Pins:** tests/apply/test_live_snapshot.py, tests/live/test_live_presets.py, tests/live/test_partial_live_presets.py, tests/presets/test_rescan_replay.py
- **Action:** Write the test first. A snapshot taken on the fake serving the 6.3 list (Task 1), with an HF filter engaged that is not `none`, holds no `junk_filter` field. `20k lp` at position 3 is one such filter. Run it red against HEAD: today the field is there. The failure must be an assertion failure. Then make `live_snapshot` leave the HF filter out, which also leaves it out of the save route and `GET /api/livepresets/snapshot`, since both build on it. Keep `_SNAPSHOT_VALUE` (`{"junk_filter": "index"}`): it is what makes the rescan's reader record `junk_filter` as a list position, the number `SetJunkFilter` takes. Without it `_named` falls back to the item's `value`, and on the 6.3 list value and position differ, so a rescan would replay the wrong filter. Remove only what the change leaves dead, and rewrite the module's comments to match. `vulture` reports dead names. Do not touch `routing.LIVE_ONLY`: the LIVE page's own HF write still routes through it. In `docs/architecture.md`, the live-snapshot paragraph says a record holds "junk filter". Rewrite it to say a record holds no HF filter, matching config presets. Use Edit and soft-wrap.

  The device-rescan replay must not change. `hqptuner/lanes/rescan.py` reads the engine through `live_snapshot` twice: `snapshot()` at line 72 builds what the replay puts back, and `_moved()` at line 137 compares against it. Behavior the owner keeps: a device rescan with auto-save on still puts the engaged HF filter back and still reports it restored. `tests/presets/test_rescan_replay.py` pins this (`SetJunkFilter` in `HELD_SETTERS`, `junk_filter` in `HELD_RESTORED`) and stays green unedited. So the record half of D-01 drops the field from the saved record only, and the rescan keeps a reader that still carries `junk_filter`. Where that split sits is the executor's call. Caller-side delta: the two `live_snapshot` calls in `hqptuner/lanes/rescan.py` and the two in `hqptuner/api/routes/livepreset.py` (lines 144 and 163), four call sites in two files. The rescan's two calls must keep reading `junk_filter`, as a list position.

  The pinned rescan tests run on the fake's built-in list, where every filter's position equals its value, so they cannot tell the two numberings apart. Add one test to `tests/presets/test_rescan_replay.py` with the fake serving the 6.3 list (Task 1) and `20k lp` engaged (position 3, value 1): a device rescan with auto-save on sends `SetJunkFilter` with 3. It is green at HEAD and must stay green; it guards the carve-out, so no red run applies. Say that in the hand-back. To check that it bites, temporarily make the rescan's reader drop `_SNAPSHOT_VALUE` and confirm it goes red. Do not commit that change.
- **Verify:** `scripts/gate.sh .venv/bin/pytest tests/apply/test_live_snapshot.py -q`: the new test is red at HEAD by an assertion failure and green after. `perl -ne 'print if /^### 5.3/../^### 5.4/' docs/architecture.md | grep -c "junk filter and adaptive"` prints 0. Today it prints 1. The same range piped to `grep -ci "no HF filter"` prints at least 1. Today it prints 0. The `### 5.4` heading still follows `### 5.3`, so the range ends there and does not run to the end of the file. `scripts/gate.sh .venv/bin/pytest tests/presets/test_rescan_replay.py -q` is green, and `git diff tests/presets/test_rescan_replay.py` shows only the one added 6.3 test, with no existing line changed. `scripts/gate.sh make check` is green. Testing scope: one engaged filter on the 6.3 list covers D-01's save half. Dropping a field does not depend on which filter is engaged or which list is served, so it needs no sweep across filters or lists. The save route and the snapshot route both call `live_snapshot`, so no REST duplicate. Stop there.

### Task 4: Applying an older live snapshot leaves the engaged HF filter as it is

- **Files:** hqptuner/api/routes/livepreset.py, tests/live/test_live_presets_hf_filter.py, docs/architecture.md
- **Reads:** hqptuner/api/routes/livepreset.py#apply_live_preset, tests/live/test_live_presets.py#_seed_presets
- **Decisions:** D-01, D-09
- **Pins:** tests/live/test_live_presets.py
- **Action:** Write the tests first, through the REST route as the legacy-rate test does. Seed a record carrying `junk_filter` beside `adaptive_volume` "1". Run on the fake serving the 6.3 list with a non-`none` HF filter already engaged. Two behaviors, one assertion each:
  - After apply, `State` `filter_junk` still reads the filter that was engaged.
  - The record's other settings applied: `adaptive` reads "1". This one catches an implementation that refuses the whole record instead of ignoring the field.

  Run them red at HEAD. The first fails there because HEAD applies the stored `junk_filter`. Then make `apply_live_preset` drop a stored `junk_filter` before the lane sees it, the way it drops `rate`. Do not re-resolve it by name: D-01 rejected that. Update the route's comment and docstring to say so. In `docs/architecture.md`'s live-snapshot paragraph, add that applying a record saved with an HF filter leaves the engaged one as it is. Use Edit and soft-wrap. If `tests/live/test_live_presets.py` has room under filepawl's cap, the tests may go there instead of the new file.
- **Verify:** `scripts/gate.sh .venv/bin/pytest tests/live -q`: the first new test is red at HEAD by an assertion failure, and both are green after. `scripts/gate.sh make check` is green. Testing scope: the two outcomes above are D-01's apply half. A 6.2 record is the same stored field, so no 6.2 case is needed. Stop there.

## Notes

- `_selected` in `hqptuner/api/routes/livepreset.py` still accepts `junk_filter` among a save body's `fields`, because `routing.live_fields()` lists it. After this plan such a save stores no HF filter and returns no error. D-01 does not say whether that body should get a 422 instead, so this plan leaves it as is. The return marker raises it for the owner.
- A saved card from before this change still shows its stored HF filter name (`names`), though apply now ignores that field. D-01 covers apply, not the card, so this plan leaves the card as is.
- A new test file may cross filepawl's watch line. Run `filepawl accept` whenever filepawl prints it.
