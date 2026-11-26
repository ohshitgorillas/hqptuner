// Rendered suite for the Output drawer's Mode row: which of its two options the served mode reading lights. The daemon
// serves the mode as the Engine's list index, so the option lit is the one valued by that index.
//
// Run: node --import ./tests/js/support/vendor-resolve.js --test tests/js/components/faceplate-drawers-output/drawers-output-mode.test.js

import test, { beforeEach } from "node:test";
import assert from "node:assert/strict";

import { configRoute } from "../../support/rendered/drawer-render.js";
import { BOTH_FILE, outputMarkup, seedForm, servedOutput, settleOutput } from "../../support/rendered/outputdrawer.js";
import { stagingWire } from "../../support/wire/wire.js";
import { attr, classes, elements } from "../../support/markup.js";

/** The Engine's list index of each mode the drawer offers. */
const INDEX = { pcm: "1", sdm: "2" };

/**
 * Serve the daemon's form with the mode in force `mode`, and settle the drawer.
 *
 * @param {"pcm" | "sdm"} mode
 */
async function serveMode(mode) {
  const file = { ...BOTH_FILE, mode };
  const served = () => servedOutput(file, undefined);
  stagingWire({ routes: configRoute(served) });
  await seedForm(served());
  await settleOutput();
}

/** The `data-v` of each lit option of the Mode row. */
const lit = () => {
  const row = outputMarkup().find((e) => classes(e).includes("drow") && attr(e, "data-k") === "output_mode");
  return elements(row?.html ?? "")
    .filter((e) => e.name === "button" && classes(e).includes("on"))
    .map((e) => attr(e, "data-v"));
};

beforeEach(async () => {
  await serveMode("pcm");
});

test("test_the_mode_row_lights_sdm_while_the_served_mode_is_the_sdm_index", async () => {
  await serveMode("sdm");
  assert.deepEqual(lit(), [INDEX.sdm]);
});

test("test_the_mode_row_lights_pcm_while_the_served_mode_is_the_pcm_index", async () => {
  await serveMode("pcm");
  assert.deepEqual(lit(), [INDEX.pcm]);
});
