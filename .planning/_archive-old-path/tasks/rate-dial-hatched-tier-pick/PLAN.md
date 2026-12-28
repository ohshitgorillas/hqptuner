---
task: rate-dial-hatched-tier-pick
branch: v2
base: 4ef05e80
---

# Task: a hatched rate tier cannot be selected

Owner, 2026-12-03, verbatim: "why the fuck can I select output rates that my hardware can't do". The owner's decision: rates the hardware can't do are not selectable.

Behavior the owner wants: on the rate dial, a hatched (unavailable) tier cannot be selected by a tap, a drag or a key (arrows, Home, End). The needle never lands on a hatched tier; a gesture aimed at one changes nothing. This holds on both dials: the Output drawer's (hatched from the device's announced rates) and the Station Builder Rates step's (hatched from the Connection answer's limits, a limit of nothing hatching the whole band). One result, so no split under `docs/spec/testing.md` rule 17.

Cause, verified by reading the code: `pickTier` in `hqptuner/static/store/faceplate/drawers/output.js` never checks `tier.unavailable`, and `dragTier` and `keyTier` go through it. Only `pinTierRate` (same file, line 273) refuses a hatched tier.

Binding: this is a fix to existing code; no file is restored from history and no history is read for content. Tests are written first and never edited to pass. `CHANGELOG.md` is the owner's alone and is not touched. No gate exemption is added. No user-facing text changes.

Out of scope, stays as it is: how the hatch is computed or drawn (`store/narrow/devicecaps.js`, `RateDial.js` rendering), the fallback for a setting already on an unreachable value (faceplate.md, the line after Uncertainty), the pin path, and "Uncertainty narrows nothing".

## Task 1: tests first, then the fix, then the spec line

Files: tests at the lane `docs/spec/testing.md` rule 15 picks (the writer chooses unit, lane, assertions and values; existing suites are `tests/js/store/faceplate/drawers-output.test.js` and `tests/js/components/faceplate-drawers-output/drawers-output-dial-source.test.js`), `hqptuner/static/store/faceplate/drawers/output.js`, `docs/spec/faceplate.md`.

Action: read `docs/spec/testing.md` in full first. Write the tests for the behavior above. Run them against the unchanged code and confirm every failure is an assertion failure of a new test (rule 8); keep the failing lines. Then make them pass in the store, at the root cause, without editing the tests. Then add the behavior to the Rate dial line in `docs/spec/faceplate.md` (line 205, the dial's own rule) as a spec rule.

Verify: the red run's output shows each new test failing on an assertion before the fix; after the fix `scripts/gate.sh npm test` exits 0; `git diff` on the new test lines between the red run and the fix is empty.

## Task 2: the whole gate

Verify: `scripts/gate.sh make check` exits 0. Commit tests, fix and spec line as one `fix:` commit of the named files. No push.

## Task 3: correct the tests 04be5e6b added

Coordinator review of 04be5e6b against `docs/spec/testing.md`, verified by reading `dragTier` and `keyTier` (both call `pickTier` with no other path unless the band pins):

- Rule 12: in `tests/js/store/faceplate/drawers-output.test.js`, `test_a_drag_onto_a_hatched_tier_stages_nothing` and `test_a_key_sending_the_needle_to_a_hatched_tier_stages_nothing` cannot fail without `test_a_tap_on_a_hatched_tier_stages_nothing` failing: all three send `pickTier` to tier 11. In the sourced suite, `test_a_tap_on_a_band_whose_limit_is_nothing_writes_nothing` cannot fail without `test_a_tap_on_a_tier_beyond_the_sources_limit_writes_nothing` failing; the whole-band hatch itself is already pinned by `test_a_limit_of_nothing_hatches_the_whole_band`.
- Rules 12 and 15: `test_a_key_stepping_onto_a_tier_beyond_the_sources_limit_writes_nothing` goes through the rendered `RateDial` to reach the same `pickTier` refusal the sourced tap test already observes at the store.
- Gap: no test kills a fix that checks the tapped `index` rather than the tier the needle lands on after `moveNeedle` clamps it into the band (a pick past the seam onto a band whose last tier is hatched). The shipped fix checks the landed tier; nothing pins that.

Files: `tests/js/store/faceplate/drawers-output.test.js`, `tests/js/components/faceplate-drawers-output/drawers-output-dial-source.test.js`.

Action: apply rule 12 and rule 15 to the tests above (delete, merge or move as the rules require; the writer chooses). Close the gap with the smallest test that kills the wrong fix named; prove its bite by a red run against the wrong fix applied locally and reverted, since the shipped fix already passes it, and quote the failing line. Touch no product code.

Verify: `scripts/gate.sh make check` exits 0. One `test:` commit of the named files. No push.

## Outcome

Shipped: `pickTier` writes nothing when the needle would land on a hatched tier, covering tap, drag and keys on the Output drawer dial and the Station Builder Rates dial; the rule is in `docs/spec/faceplate.md`'s Rate dial line. Commits: 04be5e6b (fix, tests, spec), 17effe7a (tests reshaped under testing.md rules 12 and 15, seam-clamp test added with bite shown against a tapped-index fix). Deviation: `npm test` has no script; `make test-js` ran instead. Consequence: End on a band whose top tier is hatched does nothing. `make check` green; `hqptuner:dev` rebuilt and serving.
