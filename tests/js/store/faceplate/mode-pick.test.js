// A drawer pick stages under a key the stage route takes: the Output mode row under the `mode` setter with the Engine's
// list index, and a modulator pick, whose served reading is on the live lane too, under its form field in the http buffer
// the server routes live. Neither lands in the live buffer under an empty key, which the route refuses.
//
// Run: node --import ./tests/js/support/vendor-resolve.js --test tests/js/store/faceplate/mode-pick.test.js

import test, { beforeEach } from "node:test";
import assert from "node:assert/strict";

import { discardAll, edit } from "../../../../hqptuner/static/store/actions.js";
import { fieldReading, seedReadings } from "../../support/readings.js";
import { quiesce, stagingWire } from "../../support/wire/wire.js";

/** @type {ReturnType<typeof stagingWire>} */
let wire;

beforeEach(async () => {
  wire = stagingWire();
  await seedReadings({
    mode: fieldReading("2", { name: "SDM (DSD)", lane: "live" }),
    modulator: fieldReading("8", { name: "ASDM7", lane: "live" }),
  });
  await discardAll();
  wire.stages.length = 0;
});

test("test_picking_pcm_with_sdm_in_force_sends_one_stage_request_holding_the_mode_setter_at_the_pcm_index", async () => {
  await edit("output_mode", "1");
  await quiesce(wire);
  assert.deepEqual(wire.stages, [{ live: { mode: { value: "1" } }, http: {} }]);
});

test("test_picking_the_other_modulator_sends_one_stage_request_under_its_form_field_and_no_live_key", async () => {
  await edit("sdm_modulator", "9");
  await quiesce(wire);
  assert.deepEqual(wire.stages, [{ live: {}, http: { modulator: "9" } }]);
});
