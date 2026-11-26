// Rendered suite for a drawer number box's limits: the box draws the min, max and step its field's served reading
// carries, and a typed number outside them commits as the nearest bound.
//
// Renders through preact-render-to-string; the typed value is fired through the vnode seam (tests/js/support/vnodeseam.js)
// and the store is driven at the wire by the staging fake. The row is found by its catalog key (`data-k`).
//
// Run: node --import ./tests/js/support/vendor-resolve.js --test tests/js/components/faceplate-drawers/number-bounds.test.js

import test, { beforeEach } from "node:test";
import assert from "node:assert/strict";

import { committed } from "../../../../hqptuner/static/model/store/bounds.js";
import { configRoute, drawerMarkup, drawerTree, fire } from "../../support/rendered/drawer-render.js";
import { resetDrawerStore } from "../../support/rendered/drawer-stage.js";
import { fieldReading, seedReadings } from "../../support/readings.js";
import { stagingWire } from "../../support/wire/wire.js";
import { attr, classes, elements } from "../../support/markup.js";

/** @typedef {import("../../../../hqptuner/static/store/faceplate/drawer.js").DrawerSchema} DrawerSchema */
/** @typedef {import("../../support/wire/wire.js").StagingWire} StagingWire */

/** The DAC bits field, and the limits its served reading carries. */
const BITS = "net_bits";
const LIMITS = { min: 0, max: 32, step: 1 };

/** The served readings: DAC bits at 24, with `LIMITS` as its bounds. */
const served = () => ({ [BITS]: fieldReading(24, { show: "file", lane: "restore", restarts: true, bounds: LIMITS }) });

/** A drawer of one tab holding the DAC bits row. @type {DrawerSchema} */
const BITS_DRAWER = {
  id: "bits",
  title: "bits",
  aria: "bits",
  tabs: [{ id: "only", label: "only", body: [{ row: { key: BITS } }] }],
};

/** @type {StagingWire} */
let wire;

beforeEach(async () => {
  wire = stagingWire({ routes: configRoute(served) });
  await seedReadings(served());
  await resetDrawerStore();
});

/** The number box the DAC bits row draws, or undefined when it draws none. */
const box = () => {
  const row = drawerMarkup(BITS_DRAWER).find((e) => classes(e).includes("drow") && attr(e, "data-k") === BITS);
  return elements(row?.html ?? "").find((e) => e.name === "input" && attr(e, "type") === "number");
};

for (const limit of /** @type {const} */ (["min", "max", "step"])) {
  test(`test_the_number_box_draws_the_served_${limit}`, () => {
    const drawn = box();
    assert.equal(drawn ? attr(drawn, limit) : undefined, String(LIMITS[limit]));
  });
}

for (const { name, typed, want } of [
  { name: "a_number_inside_the_bounds_commits_as_typed", typed: "12", want: "12" },
  { name: "a_number_above_the_bounds_commits_as_the_top_bound", typed: "64", want: "32" },
  { name: "a_number_below_the_bounds_commits_as_the_bottom_bound", typed: "-5", want: "0" },
  { name: "a_blank_box_commits_nothing", typed: "", want: null },
  { name: "a_non_numeric_box_commits_nothing", typed: "abc", want: null },
]) {
  test(`test_${name}`, () => {
    assert.equal(committed(typed, LIMITS), want);
  });
}

test("test_a_number_with_no_served_bounds_commits_as_typed", () => {
  assert.equal(committed("64", null), "64");
});

test("test_typing_64_in_dac_bits_stages_one_change_of_the_top_bound", async () => {
  await fire(drawerTree(BITS_DRAWER), (p, type) => type === "input" && p.type === "number", "onChange", {
    currentTarget: { value: "64" },
  });
  assert.deepEqual(wire.stages, [{ live: {}, http: { [BITS]: "32" } }]);
});
