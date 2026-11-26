// Behavioral suite for the lists a drawer row offers (hqptuner/static/store/faceplate/drawer/rows.js rowOptions): each
// list is the choices the served reading of its setting carries, in their order, and the current one is the reading's
// own value.
//
// The seam is the served readings (tests/js/support/readings.js): four settings whose readings carry the form's
// choices, no other tree. Every value and label asserted is the fixture's own.
//
// Run: node --import ./tests/js/support/vendor-resolve.js --test tests/js/store/faceplate-lists/served-choices.test.js

import test, { beforeEach } from "node:test";
import assert from "node:assert/strict";

import { rowOptions, rowValue } from "../../../../hqptuner/static/store/faceplate/drawer.js";
import { fieldReading, seedReadings } from "../../support/readings.js";

/** One setting's served choices and the value its reading shows. */
/** @type {Record<string, { choices: { value: string, label: string }[], cur: string }>} */
const SERVED = {
  sdm_conversion: {
    choices: [
      { value: "0", label: "none" },
      { value: "1", label: "XFi" },
      { value: "2", label: "XFm" },
    ],
    cur: "1",
  },
  sdm_integrator: {
    choices: [
      { value: "3", label: "FIR" },
      { value: "1", label: "IIR" },
      { value: "2", label: "IIR2" },
    ],
    cur: "2",
  },
  pcm_conversion: {
    choices: [
      { value: "5", label: "poly-sinc-short-mp" },
      { value: "4", label: "poly-sinc-short-lp" },
    ],
    cur: "5",
  },
  backend: {
    choices: [
      { value: "alsa", label: "ALSA" },
      { value: "network", label: "Network" },
      { value: "combo", label: "Combo" },
    ],
    cur: "network",
  },
};

/** The form name each catalog key's reading is served under. */
const SERVED_AS = {
  sdm_conversion: "sdm_conversion",
  sdm_integrator: "integrator",
  pcm_conversion: "pcm_conversion",
  backend: "backend",
};

beforeEach(async () => {
  await seedReadings(
    Object.fromEntries(
      Object.entries(SERVED).map(([key, { choices, cur }]) => [
        SERVED_AS[/** @type {keyof typeof SERVED_AS} */ (key)],
        fieldReading(cur, { choices }),
      ]),
    ),
  );
});

for (const [key, { choices, cur }] of Object.entries(SERVED)) {
  test(`test_${key}_lists_exactly_the_served_choices_in_their_order`, () => {
    assert.deepEqual(
      rowOptions(key).map((o) => [o.value, o.label]),
      choices.map((c) => [c.value, c.label]),
    );
  });

  test(`test_${key}_shows_the_current_choice_as_picked`, () => {
    assert.equal(rowValue(key), cur);
  });
}
