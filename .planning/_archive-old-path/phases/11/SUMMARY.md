---
phase: 11
status: complete
completed: 2026-11-27
---

# Phase 11: Spectrum options above the spectrum - Summary

Range and Frequency span sit on the Source header line at every size as inline switches; Meters, Levels floor and VU reference join them from a plate width of 1268 px (slim meter) or 1356 px (full meter) and sit in the Display popover below that; the corner Range keys and the Range buttons preference are gone.

## What shipped

- Range and Frequency span as inline view switches on the Source header, before Display, at every size - `hqptuner/static/components/faceplate/Page.js`, `hqptuner/static/components/faceplate/page/DisplayOptions.js`.
- Meters, Levels floor and VU reference as one group that sits on the header where its row holds them and in the Display popover, between Colors and Spectrum delay, where it does not - `headerHoldsMeters` in `hqptuner/static/model/gauges/meter/meters.js`, `metersOnHeader` in `hqptuner/static/store/faceplate/page/meter.js`.
- The spectrum's corner Range keys retired, with `rangeSteps`, the `.mzoom` rules and `--tap` - `hqptuner/static/components/faceplate/page/SourceMeter.js`, `hqptuner/static/css/meter.css`, `hqptuner/static/css/tokens.css`.
- The Range buttons preference retired (`rangeButtons`, `setRangeButtons`, `K_RANGE_BUTTONS`) - `hqptuner/static/store/ui/prefs.js`.
- A browser-lane test that the Source header holds one row at 13 size and pick cases, the four threshold boundaries among them - `tests/e2e/fit/test_source_header_holds_one_row.py`.
- The faceplate spec's Source section rewritten in owner-approved wording - `docs/spec/faceplate.md`.

## Commits

| Plan | Task | Commit | Description |
|---|---|---|---|
| 1 | 1 | d7a864df | The Source header carries Range, Frequency span and the meter switches |
| 1 | 2 | 8d7ff37d | The Display popover keeps Spectrum style, Colors and Spectrum delay |
| 1 | 3 | 33e358d5 | The spectrum's corner Range keys are retired |
| 1 | 4 | 533cff2b | The Range buttons preference is retired |
| 1 | 5 | d14821dc | The meter switches sit on the Source header where its row holds them, else in Display |
| 1 | 6 | f3b842c2 | The faceplate spec says which Source options sit on the header and which stay in Display |
| 1 | 7 | no commit | Hand-back: `bash .claude/task-check.sh` exit=0 on d14821dc, the owner looked at the build and answered "looks good" |

## Deviations

- [deviation] D-01 and D-13 had all five switches on the header at every size. Measured in the browser, the row needs 993 px with the slim meter and 1081 px with the full one, against 858 px available at 1133x744 and 905 px at 1180x820 and 1180x916, so it is 88 to 175 px too wide below a 1366 px plate. The owner decided: "drop vu/meters and their level switches, those can go back to Display when they don't fit". Applied in d14821dc.
- [deviation] Task 6's first approved Source passage was one line of 1274 characters, over the docs line-length gate's limit of 700. The owner approved the same content as sub-bullets plus two continuation paragraphs. Landed in f3b842c2, no exemption.

## Open items

- The no-stream state was not seen at the hand-back: the daemon was playing and was not touched.
- Each page load logs 12 console errors, `<path> attribute d: Expected number, "M28 NaN L29.9 NaN L3..."`. The path shape matches the spectrum trace in `hqptuner/static/components/faceplate/page/sourcepaint.js`, which this phase did not touch. Whether the errors exist on the tree before this phase (956a6809) is unchecked.
- The suite-time gate (`scripts/gates/testing/check_suite_time.py`) failed five runs during task 3 at +4.9 to +7.2 s over its bar while other sessions ran the same suite; reruns passed at 40.5 s and 40.2 s. The bar is untouched and the cause is not proven.
- The thresholds 1268 and 1356 px are widths measured in the browser with this host's fonts.
- `tests/support/fixtures/safari_paint_schedule.json` still records the `hqptuner.rangeButtons` storage key, left as the plan said.
- A `hqptuner.rangeButtons` value already stored in a user's browser is left unread; no clean-up code.
- The `diff` review did not fire: its gate resolves to `off`.

## Goal check

The goal is met in the form the owner chose mid-phase. `git log --oneline 956a6809..HEAD` shows six commits, d7a864df through f3b842c2. Range and Frequency span are on the Source header at every size, and the meter group moves by plate width (`hqptuner/static/model/gauges/meter/meters.js:35`, `export const headerHoldsMeters = (slim, width) => width >= HEADER_HOLDS_FROM[slim ? "slim" : "full"];`, read by `hqptuner/static/store/faceplate/page/meter.js:62`). Success criterion 1 therefore holds in full only from a 1366 px plate: at Compact and Normal three of the five named options are in Display, which is the owner's decision and not what the criterion's text says. Criterion 2 (one place only) and criterion 4 (one row, no wrap or clip) rest on the executor's report of `tests/e2e/fit/test_source_header_holds_one_row.py` at 13 of 13 and `tests/e2e/fit` at 89 of 89, and on `scripts/gate.sh make check` exit=0 at f3b842c2; the coordinator did not rerun them. Criterion 3 holds by the popover's contents at 1366 px, Spectrum style, Colors and Spectrum delay, as the executor read them in its screenshots. Missing: nobody has seen the no-stream state, and the 12 console errors per page load are unexplained.

complete locally, not CI-verified
