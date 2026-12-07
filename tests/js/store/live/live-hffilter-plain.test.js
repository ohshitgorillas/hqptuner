// Behavioral suite for the LIVE page's HF (playback) filter rows under the
// Simplified option style: with the engine listing the HQPlayer 6.3 HF filters
// and an overlay naming one of them, that filter's option in the LIVE view
// model carries the overlay's `leaf` as its `display`.
//
// The engine list is the GetJunkFilters names (wire identifiers); the overlay
// words are invented test data, never the shipped copy (docs/testing.md rule 9).
// State is driven through the store's exported signals and the pref setter.
//
// Policy (docs/testing.md): public API only, one assertion per test.
//
// Run: node --import ./tests/js/support/vendor-resolve.js --test tests/js/store/live/live-hffilter-plain.test.js

import test from "node:test";
import assert from "node:assert/strict";

import { engineState, enums, metadata } from "../../../../hqptuner/static/store/signals.js";
import { setPlainNames } from "../../../../hqptuner/static/store/ui/prefs.js";
import { liveModel } from "../../../../hqptuner/static/store/live/model.js";

const JUNK_6_3 = ["none", "18k lp", "18k mp", "20k lp", "20k mp", "30k", "40k", "50k", "2x", "4x", "8x"].map(
  (name, i) => ({ index: String(i), value: String(i), name }),
);

test("test_the_live_hf_options_carry_the_overlays_leaf_as_display_when_simplified", () => {
  metadata.value = {
    plain_names: {
      junk_filter: { entries: { "20k lp": { leaf: "Twenty straight row", short: "Twenty straight" } } },
    },
  };
  enums.value = { junk_filters: JUNK_6_3 };
  engineState.value = { filter_junk: "0" };
  setPlainNames(true);
  const option = /** @type {{ display?: string } | undefined} */ (
    liveModel.value.junk.options.find((/** @type {{ label: string }} */ o) => o.label === "20k lp")
  );
  assert.equal(option?.display, "Twenty straight row");
});
