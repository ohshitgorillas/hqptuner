# Phase 11: Spectrum options above the spectrum - Context

Gathered: 2026-11-26

Feeds: /cad-plan 11

## Scope boundary

In: five rows of the page Source section's Display popover move to the Source section's header row, in line with SOURCE: Range, Frequency span, Meters, Levels floor and VU reference; each is an inline switch there and leaves the popover; the corner +/- Range keys and the Range buttons row are retired; the header row fits on one line at every size the design system requires; `docs/spec/faceplate.md:93` and `:97` are rewritten to match.

Out: Spectrum style, Colors and Spectrum delay, which stay in the Display popover as they are; the Source drawer's spectrogram header and its controls; any new user-facing text; any `CHANGELOG.md` entry; any new stored setting; the Expanded-only `Spectrum` head row (`.mhead`).

Deferred: None

Plan shape: one plan (owner: right-sized).

## Durable decisions

- D-01 (move set): Range, Frequency span, Meters, Levels floor and VU reference move to the line with SOURCE. Spectrum style, Colors and Spectrum delay stay in the Display popover. Moving only the spectrogram head's analogues (Range and Frequency span), and moving every spectrum-only row, were the alternatives. Evidence: owner answers 2026-11-26 ("Range, Frequency span, meters/vu and their respective ranges", then "Yes, that set"); `hqptuner/static/components/faceplate/page/DisplayOptions.js:159-188`. [corrected by plan-1 deviation: the five-switch row is 88 to 175 px wider than the header below a 1366 px plate, so Meters, Levels floor and VU reference sit on the header only from 1268 px (slim meter) or 1356 px (full meter) and in Display below that]
- D-02 (Range keys retired): the corner +/- Range keys and the Range buttons row are removed; the header switch is the only Range control. `docs/spec/faceplate.md:97` ("at every size") changes with it. Keeping the keys beside the header switch was the alternative. Evidence: owner answer 2026-11-26 ("Retire the keys"); `hqptuner/static/components/faceplate/page/SourceMeter.js:105-132,177`; `hqptuner/static/components/faceplate/page/DisplayOptions.js:175-183`.
- D-03 (form): each moved option is an inline switch as on the spectrogram page's header: label, unit where it has one, then the row of choices at the 28 px view height, on one row, with no explanation line. It keeps the `view` styling, and nothing stages. A small button per option opening its own popover was the alternative. Evidence: owner answer 2026-11-26; `hqptuner/static/components/faceplate/drawers/source/Controls.js:39-66`; `hqptuner/static/css/meter.css:11-22`; `hqptuner/static/css/primitives.css:43,53,56`; `docs/spec/design-system.md:34`.

## Decisions

- D-04 (which line): "the line with SOURCE" is the Source section's header row (`.sh`: title, hairline, then the `head` slot), not the Expanded-only `Spectrum` row (`.mhead`), which is hidden at Compact and Normal. Evidence: owner confirmation 2026-11-26; `hqptuner/static/components/faceplate/Page.js:51-63,73-78`; `hqptuner/static/components/faceplate/page/SourceMeter.js:164`; `hqptuner/static/css/meter.css:94`.
- D-05 (order on the line): the moved options sit after the hairline, and Display stays on the line as its last item. Evidence: owner confirmation 2026-11-26; `hqptuner/static/components/faceplate/Page.js:59,75,80,85`; `hqptuner/static/css/page.css:13-18,87`.
- D-06 (when the meter options show): Meters, Levels floor and VU reference keep today's rule: Meters only where the Source meter offers a pick, Levels floor only with level bars, VU reference only with VU meters. Evidence: owner answer 2026-11-26; `hqptuner/static/components/faceplate/page/DisplayOptions.js:159-166`.
- D-07 (copy): labels and units stay as the popover has them, character for character: "Range" with dB, "Frequency span", "Meters", "Levels floor" with dBFS, "VU reference" with dBFS. The explanation lines of the five moved rows, and the Range buttons row's label and line, are dropped. No text is added and no `CHANGELOG.md` entry is written. Evidence: owner confirmation 2026-11-26; `hqptuner/static/components/faceplate/page/DisplayOptions.js:148-184`.
- D-08 (same state): each moved option writes the same setter and reads the same signal as its popover row does today; no new state. Frequency span still opens at Full on each load. Evidence: owner confirmation 2026-11-26; `hqptuner/static/components/faceplate/page/DisplayOptions.js:9-30,148-184`; `docs/spec/faceplate.md:93`.
- D-09 (every meter state): the moved options show whether or not a stream is playing, as the Display button does today. Showing them only while the meter is live, as the spectrogram header does, was the alternative. Evidence: owner answer 2026-11-26; `hqptuner/static/components/faceplate/Page.js:73-78`; `hqptuner/static/components/faceplate/drawers/Source.js:58-69`.
- D-10 (drawer untouched): the Source drawer's spectrogram header and its Range and Span controls are not touched. Evidence: owner confirmation 2026-11-26; `hqptuner/static/components/faceplate/drawers/source/Controls.js:79-148`; `docs/spec/faceplate.md:135-137`.
- D-11 (spec line): `docs/spec/faceplate.md:93` is rewritten whole to say which options sit on the Source header and which stay in Display; it is stale today (no Flames, Colors, Meters, VU reference, Range or Delay). Evidence: owner confirmation 2026-11-26; `docs/spec/faceplate.md:93,101,103`.
- D-12 (tests): the moved behavior is pinned tests-first in the JS lane: the header carries each moved option, a pick there writes its setting, the popover no longer offers it. The popover tests for moved rows and the tests for the Range keys are retired or retargeted by the plan, never edited to pass. Evidence: owner confirmation 2026-11-26; `tests/js/components/faceplate/page.test.js:160-210`; `tests/js/components/faceplate/display-range.test.js:69-95`; `tests/js/components/faceplate/display-span.test.js:81-87`; `tests/js/components/faceplate/display.test.js:73-83`; `docs/spec/testing.md` rules 8, 15 and 17.
- D-13 (fit sizes): the one-row fit is proved in the browser lane at every size in `fit.SIZES`: 1133x744, 1180x820, 1180x916 and 1366x1024. Evidence: owner confirmation 2026-11-26; `tests/e2e/support/fit.py:39-55`; `hqptuner/static/model/shell/plate.js:27-56`; `docs/spec/design-system.md:72`; `tests/e2e/spectrogram/test_spectrogram_header_no_scroll_bar_at_quarter_span.py`. [corrected by plan-1 deviation: the one-row fit holds at every size only with the meter group moved to Display where the row cannot hold it]
- D-14 (nothing else on the row): no alert homes on the Source section, so the row holds the title, the hairline, the moved options and Display only. Evidence: `hqptuner/static/store/faceplate/alerts.js:33-35`; `hqptuner/static/css/page.css:15-18`.

## Acceptance criteria

- [ ] AC1: The Source section's header row shows, after the hairline and before Display, an inline switch for Range and for Frequency span, and for Meters, Levels floor and VU reference wherever the Display popover shows that row today. They show with a stream playing and with none. (ci: check)
- [ ] AC2: A pick on each of the five header switches writes the same setting its Display popover row wrote, and the spectrum or meter follows it. (ci: check)
- [ ] AC3: The Display popover holds Spectrum style, Colors and Spectrum delay, and no row for Range, Frequency span, Meters, Levels floor, VU reference or Range buttons. (ci: check)
- [ ] AC4: The spectrum shows no +/- Range keys in its corner at any display format. (ci: check)
- [ ] AC5: At 1133x744, 1180x820, 1180x916 and 1366x1024, with the most header switches that size can show, the Source header is one row: no switch wraps to a second line and none is clipped. (ci: e2e)
- [ ] AC6: `docs/spec/faceplate.md` states which options sit on the Source header and which stay in Display, and no longer describes the corner Range keys.
- [ ] AC7: At the hand-back URL, at Compact, Normal and Expanded, the owner sees the five options on the line with SOURCE and each one working. (human-verify: needs owner's eyes)

## Flagged assumptions

- Whether five inline switches, the title, the hairline (min `--sp-9`) and Display fit on one row at 1133 px is unmeasured - Unclear; if wrong: AC5 fails, and since D-07 fixes the labels and D-03 the form, the way out is the owner's call, not a shrink.
- `.mblk .seg button` sizing is scoped to `.mblk` and the header row sits outside it, so a header switch takes the 40 px `.seg` default unless a rule sizes it (`hqptuner/static/css/meter.css:18`) - Confident; if wrong: nothing.
- Retiring the Range buttons row leaves the stored `rangeButtons` preference with no reader; what happens to the stored value and its setter in `hqptuner/static/store/ui/prefs.js` is the planner's call - Likely; if wrong: a dead preference trips knip or stays in storage.
- The header keeps "Frequency span" where the spectrogram page says "Span" - Confident per D-07; if wrong: a shorter label is a copy change for the owner to approve.
- The sentences rewritten at `docs/spec/faceplate.md:93` and `:97` are the owner's to approve before they land, as the Phase 9 spec sentence was - Likely; if wrong: the planner writes them.
- Phase 11 serves no requirement ID in `REQUIREMENTS.md` - Confident; if wrong: `/cad-audit` finds an orphan.
