PLAN COMPLETE

Plan: .planning/phases/11/PLAN.md

Tasks: 7 of 7

| Task | Commit | Note |
|---|---|---|
| 1 - Source header carries the five switches | d7a864df | test-first: 24 cases in source-head.test.js red on the base tree, green after; make check exit=0 |
| 2 - Display popover keeps style, colors, delay | 8d7ff37d | new popover case red (3 of 6) against Task 1's tree; display-range, display-span, display-meters tests deleted; make check exit=0 |
| 3 - Corner Range keys retired | 33e358d5 | new case red against Task 2's tree; grep clean outside the new test |
| 4 - Range buttons preference retired | 533cff2b | rangeButtons/setRangeButtons/K_RANGE_BUTTONS removed, two prefs tests deleted |
| 5 - One row at every size | d14821dc | owner ruling applied (meter group moves to Display where the row cannot hold it); tests-first; e2e 13 of 13 green; fit dir 89 of 89 green; make check exit=0 |
| 6 - Spec | f3b842c2 | owner-approved text (/tmp/cad-akx6t9/task-6-approved.txt) landed character for character, passage 1 in its sub-bullet layout; `grep -n "Range keys\|Range control\|Display holds\|Display's Meters" docs/spec/faceplate.md` prints nothing; `pre-commit run --files docs/spec/faceplate.md` exit=0, docs line-length gate Passed; no exemption |
| 7 - Hand-back | no commit (no file edit) | `bash .claude/task-check.sh` exit=0 on d14821dc, build put before the owner at the hand-back URL, owner answered "looks good" |

Task 6 same-cause mentions (rule 10.2): trace paragraph "the grid, scales and Range keys show" -> "the grid and scales show"; Expanded paragraph -> "both Levels floor and VU reference show, on the Source header where its row holds them, else in Display"; Compact / Normal "picked by Display's Meters" -> "picked by the Meters switch". All from the approved file.

Final suite: `scripts/gate.sh make check` exit=0 at f3b842c2 (log /tmp/gate-make-i854mHsz.log). Pre-commit also ran the offline pytest twice for the docs commit, Passed.

Deviations:
- [deviation] (carried, settled by owner ruling) AC5/D-13 asserted all five switches on the header at every size; measured, the row is 84 to 175 px wider than the header at 1133, 1180 and 1180x916. Owner ruling moves the meter group into Display where it does not fit.
- [deviation] Task 6: expected the earlier approved Source passage to land as one soft-wrapped line; the docs line-length gate caps lines at 700 and it was 1274. Owner approved a new layout (sub-bullets plus two continuation paragraphs); landed and gate passes.

Open items:
- The no-stream state was not seen at the hand-back (cannot be forced without touching the live daemon).
- Page load logs 12 console errors `<path> attribute d: Expected number, "M28 NaN L29.9 NaN L3..."` (snap.py --console). The path shape matches the spectrum trace in components/faceplate/page/sourcepaint.js, which this plan did not touch. Whether they exist on the pre-plan tree is unchecked.
- Suite-time gate sat near its bar earlier; passed; bar untouched.
- Thresholds 1268 and 1356 are widths measured in the browser on this host's fonts.
- `tests/support/fixtures/safari_paint_schedule.json` still records `hqptuner.rangeButtons`, left as the plan said.
- A stored `hqptuner.rangeButtons` in a user's browser is left unread, no clean-up code.
- `.planning/PROJECT.md` has an uncommitted edit that is not this plan's.
