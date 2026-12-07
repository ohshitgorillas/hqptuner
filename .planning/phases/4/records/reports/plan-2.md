PLAN COMPLETE

Full suite: `make test` (Makefile offline suite; `workflow.test_command` is null), 3582 passed, 182 deselected, green.

Plan: /home/atom/dev/hqptuner/.planning/phases/4/PLAN-2.md

Tasks: 4 of 4

| Task | Commit | Note |
|---|---|---|
| 1 - fake daemon serves the 6.3 HF list | 1b6db11b | `_junk_build: "6.3"` knob selects `_JUNK_FILTERS_6_3`; handle() call answers 11 items incl. `index="3" name="20k lp" value="1"`, plain DEFAULTS answers 3; offline suite green in the pre-commit hook |
| 2 - live-preset sibling moves to adaptive volume | 9e8f6569 | characterization tests, green before and after, so no red run applies; `grep -c junk` prints 0; file 25 passed; bite check with `adaptive_volume` dropped from `routing.DIRECT` turned the legacy-rate test red (not committed) |
| 3 - a live snapshot holds no HF filter | a0f2a572 | new test red at HEAD by AssertionError (`'junk_filter' not in {...}`), green after; `live_snapshot` drops `junk_filter`, full reader is `engine_snapshot`, used by both reads in `rescan.py`; `_SNAPSHOT_VALUE` kept; test_rescan_replay.py green unedited; doc greps 0 and 1, range ends at `### 5.4`; `make lint test` green |
| 4 - applying an older snapshot leaves the engaged HF filter | aa058708 | tests in new `tests/live/test_live_presets_hf_filter.py`; first red at HEAD by `AssertionError: assert '1' == '3'`, second green at HEAD as expected; both green after; `pytest tests/live -m "not live"` 55 passed; `make lint test` green; route explanation lives in the code comment, not the docstring, because the docstring is pinned by `docs/openapi.json` (OpenAPI snapshot gate), which is outside the lease |

Deviations: [deviation] Task 4's Verify `pytest tests/live -q` asserted an offline run; `tests/live/test_live_forms.py` is `live`-marked and reaches the production hqplayerd web UI. Running it as written made read-only GETs that the daemon refused (`hqptuner.conf.httpauth.AuthRefused: Authentication rejected`), 74 setup errors, no writes. Re-ran as `pytest tests/live -m "not live" -q`: 55 passed.

Open items: `make check`'s `lint-js` and `test-js` halves cannot run in this worktree: the `hqptuner/static/vendor/eqlab` submodule is not initialized here (tsc `TS2307: Cannot find module '../../vendor/eqlab/core/matrixspec.js'`, node `ERR_MODULE_NOT_FOUND`); initializing it means cloning from GitHub. No JS file is touched by this plan; the Python halves (`make lint test`) ran green. The worktree's `.venv` is a local overlay (a `.pth` that puts this tree first and adds the main venv's site-packages, plus copied entry scripts) so the pre-commit hooks test this tree rather than the parent checkout; it is gitignored and dies with the worktree. A `PUT /api/livepresets/{name}` body naming `junk_filter` in `fields` is still accepted by `_selected` and saves a record without it, silently; refusing it with 422 like `rate` is the fuller shape, not built because no truth or Verify asks for it and the UI lists fields from the snapshot route, which no longer offers it.
