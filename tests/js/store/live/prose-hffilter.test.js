// Behavioral suite for the HF filter's per-option prose: settings.json keys it
// by the engine's filter name, so each option finds its own text wherever the
// engine lists it. HQPlayer 6.3 inserts new filters ahead of the old ones, which
// moves every name off the position it held on 6.2.
//
// The meta here is test-owned: prose keyed by engine name, plus decoy prose
// keyed by list position, so only a name lookup reads the right sentence.

import test from "node:test";
import assert from "node:assert/strict";

import { optionDescription, selectionDescription } from "../../../../hqptuner/static/store/prose.js";
import { schema } from "../../../../hqptuner/static/store/schema.js";

const META = {
  label: "HF",
  tooltip: "HF prose.",
  options: {
    0: "Decoy at position zero.",
    1: "Decoy at position one.",
    2: "Decoy at position two.",
    none: "No-filter prose.",
    "20k": "Old twenty prose.",
    "18k lp": "Eighteen linear prose.",
  },
};

const LIST_63 = [
  { value: "0", label: "none" },
  { value: "1", label: "18k lp" },
  { value: "2", label: "made-up" },
];
const LIST_62 = [
  { value: "0", label: "none" },
  { value: "1", label: "20k" },
];

test("test_a_63_option_at_position_one_reads_its_own_name_prose", () => {
  assert.equal(optionDescription(schema.junk_filter, LIST_63[1], META), "Eighteen linear prose.");
});

test("test_a_62_option_named_20k_reads_the_20k_prose", () => {
  assert.equal(optionDescription(schema.junk_filter, LIST_62[1], META), "Old twenty prose.");
});

test("test_an_option_name_the_prose_does_not_carry_describes_nothing", () => {
  assert.equal(optionDescription(schema.junk_filter, LIST_63[2], META), "");
});

test("test_the_selected_63_filter_at_position_one_reads_its_own_name_prose", () => {
  assert.equal(selectionDescription(schema.junk_filter, "1", LIST_63, META), "Eighteen linear prose.");
});
