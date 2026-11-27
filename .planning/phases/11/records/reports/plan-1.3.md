PLAN CHECKPOINT: decision

Plan: .planning/phases/11/PLAN.md

Tasks: 5 of 7

| Task | Commit | Note |
|---|---|---|
| 1 - Source header carries the five switches | d7a864df | test-first: 24 cases in source-head.test.js red on the base tree, green after; make check exit=0 |
| 2 - Display popover keeps style, colors, delay | 8d7ff37d | new popover case red (3 of 6) against Task 1's tree; display-range, display-span, display-meters tests deleted; make check exit=0 |
| 3 - Corner Range keys retired | 33e358d5 | new case red against Task 2's tree; grep clean outside the new test |
| 4 - Range buttons preference retired | 533cff2b | rangeButtons/setRangeButtons/K_RANGE_BUTTONS removed, two prefs tests deleted |
| 5 - One row at every size | d14821dc | owner ruling applied; tests-first; e2e 13 of 13 green; fit dir 89 of 89 green; make check exit=0 |
| 6 - Spec | not committed | approved text applied character for character; `scripts/gates/check_docs.py` (in make check and pre-commit) rejects it: docs/spec/faceplate.md:93 is 1274 characters, limit 700. Patch saved at /tmp/cad-akx6t9/task-6-faceplate.patch; working tree restored to HEAD for the file |
| 7 - Hand-back | no commit (no file edit) | `bash .claude/task-check.sh` via gate.sh: exit=0, make check green, hqptuner:dev rebuilt, :8090 serving. Own screenshots read (stream playing, as the daemon was live): 1133x744 header holds Range, Frequency span, Display; meters in Display popover between Colors and Spectrum delay; 1180x820 same; 1366x1024 header holds Range, Frequency span, Levels floor, VU reference, Display, no Meters switch, no corner Range keys, popover holds style, colors, delay only. Not seen: no-stream state (cannot be forced without touching the live daemon) |

Task 6 block: the approved Source-bullet passage is one sentence pair of about 1160 characters plus the 300 characters of the bullet's kept tail, all on one logical line (soft-wrap rule). The docs gate has no pragma and allows 700. A split at a sentence boundary cannot get under 700 because the second approved sentence alone is about 1160. Splitting inside it makes a mid-sentence paragraph break, which is a layout choice the approved text did not make. Never committed a failing gate; no exemption written.

Other four passages (Range paragraph, trace, Expanded, Compact / Normal) are in the patch and pass the gate by themselves.

Deviations:
- [deviation] (carried, settled by owner ruling) AC5/D-13 asserted all five switches on the header at every size; measured, the row is 84 to 175 px wider than the header at 1133, 1180 and 1180x916. Owner ruling moves the meter group into Display where it does not fit.
- [deviation] Task 6: expected the owner-approved Source passage to land as one soft-wrapped line; observed the docs line-length gate caps lines at 700 and the passage with its kept tail is 1274.

Open items:
- Task 6 decision (see Need).
- Page load logs `<path> attribute d: Expected number, "M28 NaN L29.9 NaN L3..."` (12 console errors, snap.py --console). The path shape matches the spectrum trace in components/faceplate/page/sourcepaint.js, which this plan did not touch; not checked against the base tree, so unverified as pre-existing.
- Suite-time gate sat near its bar earlier; passed at d14821dc; bar untouched.
- Thresholds 1268 and 1356 are widths measured in the browser on this host's fonts.
- `tests/support/fixtures/safari_paint_schedule.json` still records `hqptuner.rangeButtons`, left as the plan said.
- A stored `hqptuner.rangeButtons` in a user's browser is left unread, no clean-up code.
- `.planning/PROJECT.md` has an uncommitted edit that is not this plan's.
