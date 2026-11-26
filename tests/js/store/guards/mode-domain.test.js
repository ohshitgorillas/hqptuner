// The Output mode reading is the Engine's list index (0 auto, 1 PCM, 2 SDM), and every place that reads it asks that
// domain: the shaper-fit alert's families and the snapshot builder's engine-now mode. The Output mode row's lit option
// is pinned in components/faceplate-drawers-output/drawers-output-mode.test.js, the fallback and the rate auto-hide in
// their own suites.
//
// Run: node --import ./tests/js/support/vendor-resolve.js --test tests/js/store/guards/mode-domain.test.js

import test from "node:test";
import assert from "node:assert/strict";

import { shaperAlerts } from "../../../../hqptuner/static/store/alerts/shaperfit.js";
import { pendingPreset } from "../../../../hqptuner/static/store/signals.js";
import { liveNow } from "../../../../hqptuner/static/store/faceplate/builders/snapshot.js";
import { fieldReading, seedReadings } from "../../support/readings.js";
import { reset, DSD512, PCM_4X, MODULATOR, DITHER } from "../../support/shaperfit-fixtures.js";

// Both families conflict: 40.96 MHz sits above DSD512, and 352800 above the 4x tier's 44.1k member.
const BOTH_CONFLICT = {
  sdmRate: DSD512,
  pcmRate: PCM_4X,
  floors: { sdm: { [MODULATOR]: 40960000 }, pcm: { [DITHER]: 352800 } },
};

test("test_the_sdm_index_in_force_judges_the_sdm_family_alone_while_the_pcm_chain_is_loaded", async () => {
  await reset({ chain: "pcm", mode: "2", ...BOTH_CONFLICT });
  pendingPreset.value = null;
  assert.deepEqual(
    shaperAlerts.value.map((/** @type {{ sev: string }} */ a) => a.sev),
    ["crit"],
  );
});

test("test_the_pcm_index_in_force_judges_the_pcm_family_alone_while_the_sdm_chain_is_loaded", async () => {
  await reset({ chain: "sdm", mode: "1", ...BOTH_CONFLICT });
  pendingPreset.value = null;
  assert.deepEqual(
    shaperAlerts.value.map((/** @type {{ sev: string }} */ a) => a.sev),
    ["warn"],
  );
});

for (const [index, name, record] of [
  ["0", "[source]", "auto"],
  ["1", "PCM", "pcm"],
  ["2", "SDM (DSD)", "sdm"],
]) {
  test(`test_the_engine_now_mode_reads_${record}_for_the_served_index_${index}`, async () => {
    await seedReadings({ mode: fieldReading(index, { name, lane: "live" }) });
    assert.equal(liveNow().mode, record);
  });
}
