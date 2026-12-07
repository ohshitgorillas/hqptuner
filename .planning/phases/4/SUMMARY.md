---
phase: 4
status: complete
completed: 2026-12-07
---

# Phase 4: HF filters from HQPlayer 6.3 - Summary

HQPTuner reads HQPlayer 6.3.0's eleven-entry HF filter list, shows `18k lp`, `18k mp`, `20k lp` and `20k mp` in the owner's words in Simplified, finds each option's description by engine name, and stops saving the HF filter in live snapshots.

## What shipped

- The 6.3 HF filter list, positions 0-10 with their values - `hqptuner/data/engine-enums.json`, wire note in `docs/protocol.md`
- A 6.3 HF list in the fake control daemon, positions differing from values and names with spaces - `tests/support/fake_control.py`
- Live snapshots no longer hold the HF filter, and applying an older snapshot leaves the engaged filter alone - `hqptuner/lanes/live/snapshot.py`, `hqptuner/lanes/rescan.py`, `hqptuner/api/routes/livepreset.py`
- A name-keyed HF filter plain-names overlay, served by the metadata - `hqptuner/data/junk-filter-plain-names.json`, `hqptuner/metadata.py`
- The overlay words on the Output tab's HF select and the LIVE page's HF select in Simplified - `hqptuner/static/store/plainnames.js`, `hqptuner/static/store/schema/output.js`, `hqptuner/static/components/widgets/Field.js`, `hqptuner/static/store/live/model.js`
- HF filter descriptions looked up by engine name, with the four owner-approved texts for the new filters - `hqptuner/static/store/prose.js`, `hqptuner/data/settings.json`
- The D-10 changelog line under `[Unreleased]` `### Added` - `CHANGELOG.md`

## Commits

| Plan | Task | Commit | Description |
|---|---|---|---|
| 1 | 1 | 6b45b770 | record the HQPlayer 6.3 HF filter list in the engine snapshot |
| 1 | 2 | 103e1527 | note the 6.3 GetJunkFilters positions and values |
| 2 | 1 | 1b6db11b | let the fake control daemon serve the 6.3 HF filter list |
| 2 | 2 | 9e8f6569 | use adaptive volume as the live-preset tests' good sibling |
| 2 | 3 | a0f2a572 | a live snapshot holds no HF filter |
| 2 | 4 | aa058708 | applying an older live snapshot leaves the engaged HF filter alone |
| 3 | 1 | 346c81a2 | serve a plain-names overlay for the HF filter select |
| 3 | 2 | eaabb1b2 | show the HF filter overlay on the Output tab in Simplified |
| 3 | 3 | 1b0da1b9 | list the HF filter overlay words on the LIVE page in Simplified |
| 2+3 | merge | abc322e0 | merge of `cadence/phase-4-plan-3` into `dev` |
| 4 | 1 | b29db3c4 | look up HF filter descriptions by engine name |
| 4 | 2 | 5b14d36f | describe the four HQPlayer 6.3 HF filters |
| 5 | 1 | e1da4223 | changelog names HQPlayer 6.3's new HF filters |

## Deviations

- [deviation] Plan 2 task 4: the Verify command `pytest tests/live -q` also ran the `live`-marked `tests/live/test_live_forms.py`, which made read-only GETs against the production hqplayerd web UI; the daemon refused them (`AuthRefused: Authentication rejected`, 74 setup errors, no writes). Re-run as `pytest tests/live -m "not live" -q`: 55 passed. Commit aa058708.
- [deviation] Plan 3 task 1: the Verify print used attribute access on the `PlainNamesOverlay` TypedDict, which raises AttributeError; run with `['entries']` instead, printing the four names. Commit 346c81a2.
- [deviation] Plan 3 task 3: the Verify named `scripts/gate.sh npm test`, but `package.json` has no `test` script; the JS suite ran as `make check`'s `test-js`, green. Commit 1b0da1b9.
- [deviation] Plan 4 task 1: `tests/js/store/` was at its filepawl cap of 30 files, so the commit was refused (`tests/js/store: 31 files, cap 30`). The owner approved moving the new test to `tests/js/store/live/prose-hffilter.test.js`; the plan's `files:` lease was amended to match. Commit b29db3c4.

## Open items

- ROADMAP.md Phase 4 success criteria 1, 2 and the advice half of 4 cover the junk-filter advice that D-03 took out of scope, and criterion 3 does not say "in Simplified"; `/cad-phase edit 4` brings the roadmap in line with D-02 and D-03.
- A `PUT /api/livepresets/{name}` body naming `junk_filter` in `fields` is still accepted and saved without it, silently; refusing it with 422, as `rate` is, was not built.
- The human check that the closed HF select reads "20k minimum phase" in full at 1280 px in Simplified belongs to the v2 container after porting, and was not run.
- Test fixtures still key `junk_filter` prose by index (`{ 0: "None." }`) at `tests/js/support/wire/livepresetwire.js:128`, `tests/js/components/live/livecombobox.test.js:79` and `tests/js/components/live/liveblocks.test.js:83`; no assertion reads them.
- Plans 2 and 3 ran side by side and `phase_diff` is off, so no review read the two merged together; `make check` on the merged tree (abc322e0) passed.

## Goal check

Against the phase goal as CONTEXT narrowed it (D-02, D-03), the commits plausibly deliver it. The engine snapshot now holds the 6.3 list (6b45b770, `hqptuner/data/engine-enums.json`). The four new filters show in the owner's words in Simplified on both the Output tab and the LIVE page, with red-then-green tests (346c81a2, eaabb1b2, 1b0da1b9). Each option's description is found by engine name, with the D-06 texts verbatim (b29db3c4, 5b14d36f). The changelog line is in place (e1da4223). The roadmap's advice criteria are not delivered, by decision: `hqptuner/engine/junkadvisor.py:240` still names `filter="20k"` and `hqptuner/engine/junkcurve.py:34` still has no 18k or `20k lp` corner, which D-03 keeps as they are because the advice is off in every build. Plan 2's live-snapshot change goes beyond the roadmap line; D-01 records it. The full gate `scripts/gate.sh make check` passed after the wave 2 merge and again at the end of plans 4 and 5.

complete locally, not CI-verified
