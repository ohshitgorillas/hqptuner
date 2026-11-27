PLAN CHECKPOINT: human-verify

Plan: .planning/phases/11/PLAN.md

Tasks: 5 of 7

| Task | Commit | Note |
|---|---|---|
| 1 - Source header carries the five switches | d7a864df | test-first: 24 cases in source-head.test.js red on the base tree, green after; make check exit=0 |
| 2 - Display popover keeps style, colors, delay | 8d7ff37d | new popover case red (3 of 6) against Task 1's tree; display-range, display-span, display-meters tests deleted; make check exit=0 |
| 3 - Corner Range keys retired | 33e358d5 | new case red against Task 2's tree; grep clean outside the new test |
| 4 - Range buttons preference retired | 533cff2b | rangeButtons/setRangeButtons/K_RANGE_BUTTONS removed, two prefs tests deleted |
| 5 - One row at every size | d14821dc | owner ruling applied (see below); tests-first; e2e 13 of 13 green; fit dir 89 of 89 green; make check exit=0 |
| 6 - Spec | not started | human-verify: the owner approves the passages; the planner's proposed sentences no longer match the ruling |
| 7 - Hand-back | not started | human-verify |

Task 5, owner ruling applied: Range and Frequency span are on the Source header at every plate size. Meters, Levels floor and VU reference move as one group: on the header when the plate is wide enough for the one row to hold them, in the Display popover when it is not.
- Rule (hqptuner/static/model/gauges/meter/meters.js `headerHoldsMeters`): group on the header from plate width 1268 CSS px with the slim Source meter, 1356 with the full one; the rail takes 275, so the header is 993 and 1081 px wide there, the measured widths the earlier run took (slim Levels 993, slim VU 989, full 1081). One width serves both Meters picks so the group does not change place under the pick. `metersOnHeader()` in store/faceplate/page/meter.js reads the plate signal; `SourceSwitches` and `DisplayOptions` follow it.
- Popover wording is the pre-move wording character for character (from d7a864df~1): "Meters" / "Show level bars or VU meters beside the spectrum."; "Levels floor" + "dBFS" / "Change how far down the meter range goes."; "VU reference" + "dBFS" / "Change the RMS level that reads 0 VU."; rows sit between Colors and Spectrum delay, as before. No new wording written.
- Results by size: group on the header at Expanded 1366x1024 and Auto 1366x819; in Display at Compact 1133x744, Normal 1180x820, Auto 1179x1024, 1180x915 and 1180x916.
- Tests-first: source-head.test.js and display.test.js were rewritten for the rule and run red (10 failing: popover rows absent at compact and normal, header still carrying the group there, boundary cases) before the code; green after. The e2e test (tests/e2e/fit/test_source_header_holds_one_row.py) was brought in line first (red at 9 of 12 under the old rule, per the earlier run), then green at 13 of 13 with four added boundary sizes (1267/1268 wide slim, 1355/1356 wide full). Bite: with the thresholds set to 0 the e2e fails 7 of 13 (compact, normal, three autos, slim-under, full-under). Thresholds restored.
- Ruling reads decided, per the earlier reading: slim-pick rows at compact/normal in Display follow `sourceMeters()` as before (Meters + the one meter's floor/reference).
- The 12 of the earlier run's cases are now 13: Auto sizes under the threshold have one case (the pick changes nothing on the header).
- Suite-time gate: passed at this commit (pre-commit "suite wall time against its bar" Passed twice); the bar was not touched.
- Pre-commit filepawl rejected the first commit attempt for `case[1] or ""` in the e2e file; CASES is now a plain list comprehension over SIZES order. Nothing was bypassed.

Pending, owner approval needed for Task 6 (the planner's proposed spec sentences assumed all five on the header always): the Source bullet pair must say Range and Frequency span are always on the header and Meters, Levels floor and VU reference sit on the header when its row holds them and in Display otherwise, with the Display popover holding Spectrum style, Colors, Spectrum delay and, then, those rows. The Expanded paragraph's "Display holds both Levels floor and VU reference" and the Compact / Normal paragraph's "picked by Display's Meters" also need wording that matches the rule (at Compact and Normal the pick is in Display; at Auto's widest slim layout it is on the header). The agent has written none of it.

Deviations:
- [deviation] (carried from the earlier run, now settled by the owner ruling) AC5/D-13 asserted all five switches on the header at every size; measured, the row is 84 to 175 px wider than the header at 1133, 1180 and 1180x916. The owner's ruling moves the meter group into Display where it does not fit; the "Must be true when done" lines 1 and 3 (header carries the five at every size; Display holds only style, colors, delay) hold only where the group fits.
- [deviation] expected the old suite-time near-bar problem to recur; observed it did not at this commit (bar passed).

Open items:
- The suite-time gate (`scripts/gates/testing/check_suite_time.py`) sat near its bar in the earlier run (42.6 to 44.9 s against 37.7 s + 5.0 s); passed at d14821dc; bar not accepted or changed.
- Thresholds 1268 and 1356 are widths measured in the browser on this host's fonts; the e2e boundary cases fail if a font or padding change makes the row wider than the header there.
- `tests/support/fixtures/safari_paint_schedule.json` still records `hqptuner.rangeButtons` in a captured browser's storage, left as the plan said.
- A stored `hqptuner.rangeButtons` in a user's browser is left unread, no clean-up code, as the plan said.
- Task 6 and Task 7 are human-verify and were not reached. `docs/spec/faceplate.md` is untouched; `.planning/PROJECT.md` has an uncommitted edit that is not this plan's.
