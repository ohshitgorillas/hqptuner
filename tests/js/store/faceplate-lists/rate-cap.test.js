// Behavioral suite for the shaper lists' rate chips (hqptuner/static/store/faceplate/lists/options.js): a chip is a
// cap, the highest rate the DAC handles. On the modulator list a picked cap keeps every modulator whose rate floor is
// at or below it, and a modulator with no rate floor survives any pick; on the dither list a picked cap keeps every
// dither whose rate marker is at or below it, and a dither with no marker survives any pick; with several chips
// picked, the highest pick decides.
//
// The wire is the seam (tests/js/support/listsfixture.js), widened here to three tiered modulators on the loaded SDM
// chain's <GetShapers/> enumeration, each with the rate floor its overlay records, and to one more dither on the
// dormant PCM chain's /config form whose plain leaf carries a higher rate marker. Every name asserted is the
// fixture's own.
//
// Run: node --import ./tests/js/support/vendor-resolve.js --test tests/js/store/faceplate-lists/rate-cap.test.js

import test, { afterEach, beforeEach } from "node:test";
import assert from "node:assert/strict";

import { readings } from "../../../../hqptuner/static/store/core/readings.js";
import { seedReadings } from "../../support/readings.js";
import { flushNarrowing } from "../../../../hqptuner/static/store/narrow/persist.js";
import { narrowedOptions } from "../../../../hqptuner/static/store/faceplate/lists/options.js";
import { setFacet } from "../../../../hqptuner/static/store/faceplate/lists/facets.js";
import { enums, metadata } from "../../../../hqptuner/static/store/signals.js";
import { favoritesWire } from "../../support/wire/favoriteswire.js";
import { loadLists, resetLists } from "../../support/listsfixture.js";
import { serveTieredModulators } from "../../support/shaperfit-fixtures.js";

const MOD_256 = "DSD7 256+fs";
const MOD_512 = "ASDM7EC 512+fs";
const MOD_1024 = "ASDM7EC 1024+fs";

const TIER_256 = "256+";
const TIER_512 = "512+";

/** The engine names of the tiered modulators, with the rate floor each one's overlay records. */
const TIERED = [
  { name: MOD_256, min_rate_hz: 10240000 },
  { name: MOD_512, min_rate_hz: 20480000 },
  { name: MOD_1024, min_rate_hz: 40960000 },
];

const DITHER_4X = "NS9";
const DITHER_16X = "LNS15";
const MARKER_4X = "≥4x";

/** Add a dither whose plain leaf carries a rate marker above the fixture's own NS9 to the dormant PCM chain's form. */
async function serveHigherDither() {
  const served =
    /** @type {Record<string, import("../../../../hqptuner/static/model/store/reading.js").FieldReading>} */ (
      readings.value?.fields
    );
  await seedReadings({
    ...served,
    dither: { ...served.dither, choices: [...served.dither.choices, { value: "6", label: DITHER_16X }] },
  });
  const meta = metadata.value;
  const dithers = meta.plain_names.dithers;
  metadata.value = {
    ...meta,
    plain_names: {
      ...meta.plain_names,
      dithers: {
        ...dithers,
        entries: {
          ...dithers.entries,
          [DITHER_16X]: { family: "Noise shaping", variant: null, leaf: "Fifteenth order, ≥16x", short: DITHER_16X },
        },
      },
    },
  };
}

beforeEach(async () => {
  favoritesWire();
  resetLists();
  await loadLists();
});

afterEach(async () => {
  await flushNarrowing();
});

/**
 * The engine names a key's list keeps under the narrowing set, sorted so engine order plays no part.
 *
 * @param {string} key
 */
const kept = (key) =>
  narrowedOptions(key, "1x")
    .map((o) => o.v)
    .sort();

const MOD_ANY_RATE = "ASDM5";
const DITHER_UNMARKED = "TPDF";
const MARKER_2X = "≥2x";

/** The tiered modulators plus one whose overlay records no rate floor. */
function serveTieredAndUnflooredModulators() {
  serveTieredModulators(TIERED);
  enums.value = {
    ...enums.value,
    shapers: [...enums.value.shapers, { index: "3", value: "0", name: MOD_ANY_RATE }],
  };
}

/** The dithers a list keeps among the two that carry a rate marker, sorted. */
const keptMarkedDithers = () => kept("pcm_dither").filter((v) => v === DITHER_4X || v === DITHER_16X);

test("test_a_modulator_rate_cap_keeps_the_modulators_at_or_below_it_and_drops_those_above", () => {
  serveTieredModulators(TIERED);
  setFacet("modTier", [TIER_512]);
  assert.deepEqual(kept("sdm_modulator"), [MOD_256, MOD_512].sort());
});

test("test_a_modulator_with_no_rate_floor_survives_a_rate_cap", () => {
  serveTieredAndUnflooredModulators();
  setFacet("modTier", [TIER_256]);
  assert.equal(kept("sdm_modulator").includes(MOD_ANY_RATE), true);
});

test("test_the_highest_of_several_picked_modulator_rate_caps_decides", () => {
  serveTieredModulators(TIERED);
  setFacet("modTier", [TIER_256, TIER_512]);
  assert.deepEqual(kept("sdm_modulator"), [MOD_256, MOD_512].sort());
});

test("test_a_dither_rate_cap_keeps_the_marked_dithers_at_or_below_it_and_drops_those_above", async () => {
  await serveHigherDither();
  setFacet("ditherRate", [MARKER_4X]);
  assert.deepEqual(keptMarkedDithers(), [DITHER_4X]);
});

test("test_a_dither_with_no_rate_marker_survives_a_rate_cap", async () => {
  await serveHigherDither();
  setFacet("ditherRate", [MARKER_4X]);
  assert.equal(kept("pcm_dither").includes(DITHER_UNMARKED), true);
});

test("test_the_highest_of_several_picked_dither_rate_caps_decides", async () => {
  await serveHigherDither();
  setFacet("ditherRate", [MARKER_2X, MARKER_4X]);
  assert.deepEqual(keptMarkedDithers(), [DITHER_4X]);
});
