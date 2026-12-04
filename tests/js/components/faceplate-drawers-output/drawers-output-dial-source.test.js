// Rendered suite for the rate dial given a source other than the drawer's pending buffer
// (components/faceplate/drawers/output/RateDial.js over store/faceplate/drawers/output.js): the two band limits it reads
// come from the source, a tier pick, a drag or an arrow key writes to the source and not the buffer, the hatch comes
// from the limits the source supplies, and under it the dial has no pin picker, no playing lamp and no restart mark,
// whatever the drawer's own state is. The drawer's dial with no source is pinned by drawers-output.test.js and
// drawers-output-pin.test.js.
//
// Renders through preact-render-to-string; a key is fired through the vnode seam. Tiers are found by their position
// (`data-i`, PCM 1x..32x are 0..5, SDM 64x..2048x are 6..11), the pin picker by its `data-pin`.
//
// Run: node --import ./tests/js/support/vendor-resolve.js --test tests/js/components/faceplate-drawers-output/drawers-output-dial-source.test.js

import test, { beforeEach } from "node:test";
import assert from "node:assert/strict";
import { render } from "preact-render-to-string";

import { useStorage } from "../../support/storage.js";
import { quiesce, stagingWire } from "../../support/wire/wire.js";
import { fieldReading } from "../../support/readings.js";
import { attr, classes, elements } from "../../support/markup.js";

useStorage();

const { html } = await import("../../../../hqptuner/static/lib/dom.js");
const { RateDial } = await import("../../../../hqptuner/static/components/faceplate/drawers/output/RateDial.js");
const { engineState, engineStatus, enums, metadata } = await import("../../../../hqptuner/static/store/signals.js");
const { discardAll, edit } = await import("../../../../hqptuner/static/store/actions.js");
const { effective } = await import("../../../../hqptuner/static/store/resolve.js");
const { openPopover } = await import("../../../../hqptuner/static/store/faceplate/view.js");
const { setAllowPinnedRates } = await import("../../../../hqptuner/static/store/ui/prefs.js");
const { dialView, dragTier, pickTier } = await import("../../../../hqptuner/static/store/faceplate/drawers/output.js");
const { engineRoute, keyEvent, seedForm, slider } = await import("../../support/rendered/outputdrawer.js");
const { fire } = await import("../../support/rendered/drawer-render.js");

/** @typedef {import("../../../../hqptuner/static/store/faceplate/drawers/output.js").DialSource} DialSource */

const STANDA = "naa-7bdbb6cb/hw:CARD=Standa,DEV=0";
const PCM_2X = 1;
const PCM_4X = 2;
const PCM_8X = 3;
const SDM_256X = 8;

/** The buffer's own limits: PCM 4x and SDM 256x. */
const BUFFER = { pcm_rate: "192000", sdm_rate: "12288000" };

/** What the source holds, and every write it was sent. @type {Record<string, string>} */
let held = {};
/** @type {[string, string][]} */
let written = [];

/** @type {{ pcm?: number, sdm?: number }} */
let limits = {};

/** @returns {DialSource} */
const source = () => ({
  read: (key) => held[key],
  write: (key, value) => {
    written.push([key, value]);
    held[key] = value;
  },
  limits,
});

/** @type {ReturnType<typeof stagingWire>} */
let wire;

beforeEach(async () => {
  wire = stagingWire({ routes: engineRoute });
  await seedForm(
    {
      defaults_samplerate: fieldReading(BUFFER.pcm_rate, { show: "file", restarts: true }),
      defaults_bitrate: fieldReading(BUFFER.sdm_rate, { show: "file", restarts: true }),
      mode: "pcm",
      backend: "network",
      net_dop: false,
      net_device: STANDA,
    },
    { net_device: [{ value: STANDA, label: STANDA }] },
  );
  engineState.value = { state: "0" };
  engineStatus.value = { status: { active_rate: "352800" }, metadata: {} };
  enums.value = null;
  metadata.value = null;
  openPopover.value = null;
  setAllowPinnedRates(true);
  await quiesce(wire);
  await discardAll();
  held = { pcm_rate: "96000", sdm_rate: "6144000" };
  written = [];
  limits = {};
});

const dial = () => elements(render(html`<${RateDial} source=${source()} />`));

/** The positions of the tier printings carrying `cls`. @param {string} cls */
const tiersWith = (cls) =>
  dial()
    .filter((e) => e.name === "g" && attr(e, "data-i") !== undefined && classes(e).includes(cls))
    .map((e) => attr(e, "data-i"));

test("test_the_dial_reads_its_two_limits_from_the_source", () => {
  assert.deepEqual(tiersWith("sel"), [String(PCM_2X), "7"]);
});

test("test_a_key_writes_the_source_and_not_the_pending_buffer", async () => {
  await fire(html`<${RateDial} source=${source()} />`, slider("pcm"), "onKeyDown", keyEvent("ArrowRight"));
  assert.deepEqual([written, effective("pcm_rate")], [[["pcm_rate", "192000"]], BUFFER.pcm_rate]);
});

test("test_a_tier_pick_writes_the_source_and_not_the_pending_buffer", async () => {
  await pickTier("sdm", SDM_256X, source());
  assert.deepEqual([written, effective("sdm_rate")], [[["sdm_rate", "12288000"]], BUFFER.sdm_rate]);
});

test("test_a_drag_across_a_tier_writes_the_source", async () => {
  await dragTier("pcm", PCM_4X, source());
  assert.deepEqual(written, [["pcm_rate", "192000"]]);
});

test("test_a_pick_on_the_tier_the_needle_holds_writes_nothing", async () => {
  await pickTier("pcm", PCM_2X, source());
  assert.deepEqual(written, []);
});

test("test_the_hatch_stands_beyond_the_limits_the_source_supplies", () => {
  limits = { pcm: 192000, sdm: 6144000 };
  assert.deepEqual(tiersWith("unav"), [String(PCM_8X), "4", "5", "8", "9", "10", "11"]);
});

test("test_a_limit_of_nothing_hatches_the_whole_band", () => {
  limits = { sdm: 0 };
  assert.deepEqual(tiersWith("unav"), ["6", "7", "8", "9", "10", "11"]);
});

test("test_a_tap_on_a_tier_beyond_the_sources_limit_writes_nothing", async () => {
  limits = { pcm: 192000 };
  await pickTier("pcm", PCM_8X, source());
  assert.deepEqual(written, []);
});

test("test_a_key_stepping_onto_a_tier_beyond_the_sources_limit_writes_nothing", async () => {
  limits = { pcm: 192000 };
  held.pcm_rate = "192000";
  await fire(html`<${RateDial} source=${source()} />`, slider("pcm"), "onKeyDown", keyEvent("ArrowRight"));
  assert.deepEqual(written, []);
});

test("test_a_tap_on_a_band_whose_limit_is_nothing_writes_nothing", async () => {
  limits = { sdm: 0 };
  await pickTier("sdm", SDM_256X, source());
  assert.deepEqual(written, []);
});

test("test_a_source_with_no_limits_hatches_nothing", () => {
  assert.deepEqual(tiersWith("unav"), []);
});

test("test_the_dial_carries_no_pin_picker_no_playing_lamp_and_no_restart_mark", () => {
  const all = dial();
  assert.deepEqual(
    [
      all.some((e) => attr(e, "data-pin") !== undefined),
      all.some((e) => e.name === "circle" && classes(e).includes("playing")),
      all.some((e) => attr(e, "data-testid") === "restart-mark"),
    ],
    [false, false, false],
  );
});

test("test_a_band_the_buffer_has_staged_does_not_read_dirty_on_the_sourced_dial", async () => {
  await edit("pcm_rate", "384000");
  assert.deepEqual([dialView().dirty.pcm, dialView(source()).dirty], [true, { pcm: false, sdm: false }]);
});
