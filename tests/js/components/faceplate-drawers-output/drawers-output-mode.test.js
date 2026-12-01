// Rendered suite for the Output drawer's Mode row: the options it offers, which of them the served mode reading lights,
// and what a tap on Auto stages. The daemon serves the mode as the Engine's list index, so the option lit is the one
// valued by that index, and a tap stages the `mode` setter at the tapped option's index.
//
// A tap is fired through the vnode seam (tests/js/support/vnodeseam.js), since server rendering fires no events: the
// option's vnode is the one at the same place among the drawer's option buttons of that value as the option inside the
// Mode row is in the markup.
//
// Run: node --import ./tests/js/support/vendor-resolve.js --test tests/js/components/faceplate-drawers-output/drawers-output-mode.test.js

import test, { beforeEach } from "node:test";
import assert from "node:assert/strict";

import { MODE_CONTROL } from "../../../../hqptuner/static/store/schema/options.js";
import { configRoute, within } from "../../support/rendered/drawer-render.js";
import {
  BOTH_FILE,
  outputMarkup,
  outputTree,
  seedForm,
  servedOutput,
  settleOutput,
} from "../../support/rendered/outputdrawer.js";
import { quiesce, stagingWire } from "../../support/wire/wire.js";
import { renderTree } from "../../support/vnodeseam.js";
import { attr, classes, elements } from "../../support/markup.js";

/** The Engine's list index of each output mode. */
const INDEX = { auto: "0", pcm: "1", sdm: "2" };

/** @type {import("../../support/wire/wire.js").StagingWire} */
let wire;

/**
 * Serve the daemon's form with the mode in force `mode`, and settle the drawer.
 *
 * @param {"auto" | "pcm" | "sdm"} mode
 */
async function serveMode(mode) {
  const file = { ...BOTH_FILE, mode };
  const served = () => servedOutput(file, undefined);
  wire = stagingWire({ routes: configRoute(served) });
  await seedForm(served());
  await settleOutput();
  wire.stages.length = 0;
}

/**
 * The Mode row among `all`.
 *
 * @param {import("../../support/markup.js").MarkupElement[]} all
 */
const modeRow = (all) => all.find((e) => classes(e).includes("drow") && attr(e, "data-k") === "output_mode");

/** The option buttons of the Mode row, in document order. */
const options = () => elements(modeRow(outputMarkup())?.html ?? "").filter((e) => e.name === "button");

/** The `data-v` of each lit option of the Mode row. */
const lit = () =>
  options()
    .filter((e) => classes(e).includes("on"))
    .map((e) => attr(e, "data-v"));

/**
 * Tap the Mode row's option valued `value`, and let the wire go quiet. Nothing is tapped when the row draws no such
 * option, or when the drawer's option buttons of that value do not pair one to one with their vnodes.
 *
 * @param {string} value
 */
async function tapMode(value) {
  const { out, seen } = renderTree(outputTree());
  const all = elements(out);
  const row = modeRow(all);
  const buttons = all.filter((e) => e.name === "button" && attr(e, "data-v") === value);
  const at = row ? buttons.findIndex((e) => within(e, row)) : -1;
  const vnodes = seen.filter((v) => v.type === "button" && v.props?.["data-v"] === value);
  const hit = at >= 0 && vnodes.length === buttons.length ? vnodes[at] : undefined;
  const fn = /** @type {(() => unknown) | undefined} */ (hit?.props.onClick);
  if (fn) await fn();
  await quiesce(wire);
}

beforeEach(async () => {
  await serveMode("pcm");
});

test("test_the_mode_row_offers_every_output_mode_in_the_mode_controls_order", () => {
  assert.deepEqual(
    options().map((e) => attr(e, "data-v")),
    MODE_CONTROL.map((o) => o.value),
  );
});

test("test_the_mode_row_lights_sdm_while_the_served_mode_is_the_sdm_index", async () => {
  await serveMode("sdm");
  assert.deepEqual(lit(), [INDEX.sdm]);
});

test("test_the_mode_row_lights_pcm_while_the_served_mode_is_the_pcm_index", async () => {
  await serveMode("pcm");
  assert.deepEqual(lit(), [INDEX.pcm]);
});

test("test_the_mode_row_lights_auto_while_the_served_mode_is_the_auto_index", async () => {
  await serveMode("auto");
  assert.deepEqual(lit(), [INDEX.auto]);
});

test("test_tapping_auto_with_pcm_in_force_stages_the_mode_setter_at_the_auto_index", async () => {
  await tapMode(INDEX.auto);
  assert.deepEqual(wire.stages, [{ live: { mode: { value: INDEX.auto } }, http: {} }]);
});
