// Behavioral suite for the HF (playback) filter select under the Simplified
// option style. HQPlayer 6.3 enumerates four HF filters whose engine names are
// terse tokens; a flat overlay under the `junk_filter` key names them in words,
// and only them. While Simplified is on:
//
//   - the control's closed label for a named filter is the overlay's `short`,
//     and its options carry the overlay's `leaf` as `display`;
//   - the field takes the `plain` width class, but only when the engine lists a
//     name the overlay knows: on a 6.2 list, which carries none of them, the
//     field keeps its compact width;
//   - the options stay in the engine's own order, `none` first, rather than the
//     named filters sorting ahead of the rest.
//
// The engine lists are the GetJunkFilters names (wire identifiers); the overlay
// words are invented test data, never the shipped copy (docs/testing.md rule 9).
// State is driven through the store's exported signals and the pref setter.
//
// Policy (docs/testing.md): public API only, one assertion per test.
//
// Run: node --import ./tests/js/support/vendor-resolve.js --test tests/js/store/narrow/plainnames-hffilter.test.js

import test from "node:test";
import assert from "node:assert/strict";

import { reset, META } from "../../support/field-harness.js";
import { enums } from "../../../../hqptuner/static/store/signals.js";
import { setPlainNames } from "../../../../hqptuner/static/store/ui/prefs.js";
import { enumOptions } from "../../../../hqptuner/static/store/ui/options.js";
import { decorateOptions, plainClosedLabel } from "../../../../hqptuner/static/store/plainnames.js";
import { output } from "../../../../hqptuner/static/store/schema/output.js";
import { widthClasses } from "../../../../hqptuner/static/components/widgets/Field.js";

/** @typedef {import("../../../../hqptuner/static/components/widgets/Field.js").FieldEntry} FieldEntry */

const HF = /** @type {FieldEntry} */ (output.junk_filter);

/**
 * One engine list in GetJunkFilters shape, indexed by position.
 *
 * @param {string[]} names
 */
const junkList = (names) => names.map((name, i) => ({ index: String(i), value: String(i), name }));

const LIST_6_3 = junkList(["none", "18k lp", "18k mp", "20k lp", "20k mp", "30k", "40k", "50k", "2x", "4x", "8x"]);
const LIST_6_2 = junkList(["none", "20k", "30k", "40k", "50k", "2x", "4x", "8x"]);

const META_HF = {
  ...META,
  plain_names: {
    junk_filter: {
      entries: {
        "18k lp": { leaf: "Eighteen straight row", short: "Eighteen straight" },
        "18k mp": { leaf: "Eighteen early row", short: "Eighteen early" },
        "20k lp": { leaf: "Twenty straight row", short: "Twenty straight" },
        "20k mp": { leaf: "Twenty early row", short: "Twenty early" },
      },
      families: {},
      variants: {},
    },
  },
};

/**
 * Seed the overlay, the engine's HF list and the Simplified pref.
 *
 * @param {Record<string, string>[]} list
 */
async function simplified(list) {
  await reset({ meta: META_HF });
  enums.value = { junk_filters: list };
  setPlainNames(true);
}

/**
 * The class string as the tokens a class attribute means.
 *
 * @param {FieldEntry} entry
 * @returns {string[]}
 */
const tokens = (entry) => widthClasses(entry).split(/\s+/).filter(Boolean);

test("test_the_hf_controls_closed_label_reads_the_overlays_short_when_simplified", async () => {
  await simplified(LIST_6_3);
  assert.equal(plainClosedLabel(HF.plainNames || "", "20k mp"), "Twenty early");
});

test("test_the_hf_controls_options_carry_the_overlays_leaf_as_display_when_simplified", async () => {
  await simplified(LIST_6_3);
  const options = decorateOptions(enumOptions("junk_filters"), HF.plainNames || "");
  const option = /** @type {{ display?: string } | undefined} */ (options.find((o) => o.label === "18k mp"));
  assert.equal(option?.display, "Eighteen early row");
});

test("test_the_hf_field_takes_the_plain_width_class_on_a_6_3_list_when_simplified", async () => {
  await simplified(LIST_6_3);
  assert.equal(tokens(HF).includes("plain"), true);
});

// Built from the schema entry with the overlay key set, so the case holds
// whatever the schema entry carries: the width follows the listed names.
test("test_the_hf_field_keeps_its_compact_width_on_a_6_2_list_when_simplified", async () => {
  await simplified(LIST_6_2);
  assert.equal(tokens({ ...HF, plainNames: "junk_filter" }).includes("plain"), false);
});

test("test_the_hf_options_stay_in_the_engines_order_when_simplified", async () => {
  await simplified(LIST_6_3);
  assert.deepEqual(
    decorateOptions(enumOptions("junk_filters"), "junk_filter").map((o) => o.value),
    LIST_6_3.map((o) => o.index),
  );
});
