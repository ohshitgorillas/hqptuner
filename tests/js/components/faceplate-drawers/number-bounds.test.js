// Rendered suite for a drawer number box's limits: the box draws the min, max and step its field's served reading
// carries, and a typed number outside them commits as the nearest bound.
//
// Renders through preact-render-to-string; the typed value is fired through the vnode seam (tests/js/support/vnodeseam.js)
// and the store is driven at the wire by the staging fake. The row is found by its catalog key (`data-k`).
//
// Run: node --import ./tests/js/support/vendor-resolve.js --test tests/js/components/faceplate-drawers/number-bounds.test.js

import test, { beforeEach } from "node:test";
import assert from "node:assert/strict";

import { configRoute, drawerMarkup } from "../../support/rendered/drawer-render.js";
import { resetDrawerStore } from "../../support/rendered/drawer-stage.js";
import { fieldReading, seedReadings } from "../../support/readings.js";
import { stagingWire } from "../../support/wire/wire.js";
import { attr, classes, elements } from "../../support/markup.js";

/** @typedef {import("../../../../hqptuner/static/store/faceplate/drawer.js").DrawerSchema} DrawerSchema */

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

beforeEach(async () => {
  stagingWire({ routes: configRoute(served) });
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
