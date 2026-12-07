# Phase 4: HF filters from HQPlayer 6.3 - Context

Gathered: 2026-12-06

Feeds: /cad-plan 4

## Scope boundary

In: the HF filter select on an engine listing the 6.3 filters (`none`, `18k lp`, `18k mp`, `20k lp`, `20k mp`, `30k`, `40k`, `50k`, `2x`, `4x`, `8x`, whose positions differ from their values): plain words for the four new filters in Simplified option style, per-option descriptions looked up by engine name, live snapshots no longer holding the HF filter, the `junk_filters` list in `hqptuner/data/engine-enums.json`, a 6.3 junk list in the fake daemon, and the owner's changelog line. 6.2 (plain `20k`) behaves as today.

Out: the junk-filter advice and auto-pilot (`hqptuner/engine/junkcurve.py` `CORNER_KHZ`, `hqptuner/engine/junkadvisor.py` `treated()` and the 20k verdict, `hqptuner/lanes/autopilot.py`, `hqptuner/core/autopilotops.py`), withdrawn behind `ADVISOR_ENABLED` (`b5aa531f`); config presets, which cannot hold the HF filter; the device-rescan replay, which replays the engine's own state.

Deferred: the reworked recommendation system that replaces auto-pilot (owner, 2026-12-06), outside this phase.

Plan shape: multiple plans (owner: "several plans" inside this phase).

Roadmap drift: ROADMAP.md Phase 4 success criteria 1 and 2 and the advice half of criterion 4 cover the withdrawn advice, and criterion 3 does not say "in Simplified"; D-02 and D-03 replace them, and `/cad-phase edit 4` brings the roadmap in line. REQUIREMENTS.md holds no row for this phase.

## Durable decisions

- D-01 (Live snapshots): a live snapshot no longer saves the HF filter, matching config presets, and applying a snapshot saved before this change ignores its saved `junk_filter`, so the engaged HF filter stays as it is. Rejected: keeping it and re-resolving it by name on apply (a 6.2 snapshot's `20k` as 6.3's `20k lp`). Evidence: `hqptuner/lanes/live/snapshot.py:44-45`, `:52` (`_SNAPSHOT_FIELDS = (*ROUTABLE, *LIVE_ONLY)`), `hqptuner/lanes/live/routing.py:243`, `:255`; owner answer 2026-12-06.
- D-02 (Plain words in Simplified only): with Option style Simplified, `18k lp`, `18k mp`, `20k lp` and `20k mp` show as "18k linear phase", "18k minimum phase", "20k linear phase" and "20k minimum phase"; Standard shows the engine's tokens, as every other select does. Rejected: showing the words whatever the setting. Evidence: `hqptuner/static/store/ui/prefs.js:101-105`, `hqptuner/static/store/plainnames.js:122-124`, `:175-177`; owner answer 2026-12-06, owner copy 2026-12-06.
- D-03 (Advice out of scope): the junk-filter advice and auto-pilot no longer exist as features in v1, so this phase changes neither and the 20k verdict keeps naming `20k`. Rejected: teaching the advice the 6.3 names. Evidence: `b5aa531f` (`ADVISOR_ENABLED` off in every build), `hqptuner/engine/junkadvisor.py:240`; owner answer 2026-12-06.

## Decisions

- D-04 (Overlay): the words come from a new name-keyed flat overlay following the `*-plain-names.json` pattern, registered in `metadata.OVERLAYS` and gated by `scripts/gates/check_metadata.py`; the HF select's schema entry gains `plainNames`. The closed select shows the owner's words in full; the other overlays' habit of dropping "phase" from `short` does not apply. `none`, `20k`, `30k`, `40k`, `50k`, `2x`, `4x` and `8x` get no entry and show raw. Evidence: `hqptuner/metadata.py:55-94`, `hqptuner/data/sdm-conversion-plain-names.json`, `hqptuner/static/store/plainnames.js:110-170`, `hqptuner/static/store/schema/dsp.js:38`, `hqptuner/static/store/schema/output.js:155-171`.
- D-05 (Width): the compact `sm` select width (7rem) is checked against `docs/design-system.md` for labels up to 17 characters ("20k minimum phase"). Evidence: `hqptuner/static/store/schema/output.js:168-170`, `hqptuner/static/css/base/tokens.css:180`.
- D-06 (Descriptions): the HF filter's per-option descriptions in `hqptuner/data/settings.json` are looked up by engine name, not list position; today's text stays for `none`, `20k`, `30k`, `40k`, `50k`, `2x`, `4x` and `8x`. The four new filters get the owner-approved text, verbatim. `18k lp`: "Useful for cleaning up RedBook and higher resolution content with distorted and noisy highest frequencies. It will place a very sharp roll-off (brickwall) linear phase filter at 18 kHz." `18k mp`: "Minimum phase version of the 18 kHz filter, with no pre-ringing." `20k lp`: "Useful for cleaning up fake hi-res content when such is observed through metering. It will place a sharp roll-off linear phase filter at 20 kHz." `20k mp`: "Minimum phase version of the 20 kHz filter, with no pre-ringing." Evidence: `hqptuner/data/settings.json:94-107`, `hqptuner/static/store/prose.js:230`, `:252`, manual §8 p. 54; owner approval 2026-12-06.
- D-07 (Enum snapshot): `junk_filters` in `hqptuner/data/engine-enums.json` becomes the 6.3 list (positions 0-10 with their values), edited by hand from the read-only probe; `scripts/probes/capture_pcm_enums.py` is not used, since it writes `SetMode` to the live daemon. Evidence: `hqptuner/data/engine-enums.json:850-891`, `scripts/probes/capture_pcm_enums.py:60`.
- D-08 (Fake daemon): the fake control daemon gains a 6.3 junk list whose positions differ from its values and whose names contain spaces. Evidence: `tests/support/fake_control.py:371`, `:438-450`.
- D-09 (Tests): new behavior is written tests-first, red against current code; tests pinning 6.2 behavior stay and are never edited to pass. Evidence: `docs/testing.md` rule 8.
- D-10 (Changelog): the only entry, under `[Unreleased]` `### Added`, verbatim: `- **Support for HQPlayer 6.3's new high-frequency filters**, 18k in linear and minimum phase and 20k in minimum phase.` No other line for this phase. Evidence: `CHANGELOG.md:5-17`, `:121`; owner approval 2026-12-06.

## Acceptance criteria

- [ ] AC1: With the engine listing the 6.3 HF filters and Option style Simplified, the HF filter select shows `18k lp`, `18k mp`, `20k lp` and `20k mp` as "18k linear phase", "18k minimum phase", "20k linear phase" and "20k minimum phase", in full in the closed select.
- [ ] AC2: With the engine listing the 6.3 HF filters and Option style Standard, the HF filter select shows the engine's own names unchanged.
- [ ] AC3: With the engine listing the 6.3 HF filters, each option shows its own description: the four D-06 texts for the new filters and today's text for `none`, `30k`, `40k`, `50k`, `2x`, `4x` and `8x`.
- [ ] AC4: With the engine listing the 6.2 HF filters (`20k` at value 1), the HF filter select shows the same names and descriptions as today in both option styles.
- [ ] AC5: A live snapshot taken with any HF filter engaged holds no HF filter, and applying a live snapshot saved before this change leaves the engaged HF filter as it was.
- [ ] AC6: `CHANGELOG.md` `[Unreleased]` `### Added` holds the D-10 line verbatim, and no other line for this phase.

## Flagged assumptions

- Whether 6.3's `State` `filter_junk` reports the list position or the engine value is unknown; HQPTuner reads it as a position (`hqptuner/engine/trackcontext.py:65-78`, `hqptuner/lanes/live/routing.py:255`, `hqptuner/static/store/live/model.js:41-49`). The plan settles it with an idle-gated `SetJunkFilter` plus `State` readback under the `live-daemon` skill before relying on either reading - Unclear; if wrong: on 6.3 an engaged `20k lp` (value 1) reads back as `18k lp` (position 1).
- A name the running engine lists that has no overlay entry or description keeps today's fallback (raw name, no description) - Likely; if wrong: a future filter shows another filter's text.
