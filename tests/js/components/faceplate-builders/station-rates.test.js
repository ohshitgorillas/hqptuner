// Rendered suite for hqptuner/static/components/faceplate/builders/StationRates.js: the Station builder's Rates step. The
// rate dial is the drawer's own, given the builder's copy as its source: a pick writes the copy and never the shared
// pending buffer, and the tiers beyond the limits the Connection answer fixed are hatched. The DSD support and DSD rates
// rows are on Connection, not here. Once the device's DSD rates are known, from the Connection
// check's answer or the held announcement naming the station's device, the block of what the hardware supports is
// printed, its 48kHz DSD line read from those rates with no button and no request of its own.
//
// Driven at the wire, as station-steps.test.js is. Taps and keys are fired through the vnode seam. Every sentence
// asserted is read from the copy module, never retyped.
//
// Run: node --import ./tests/js/support/vendor-resolve.js --test tests/js/components/faceplate-builders/station-rates.test.js

import { test, beforeEach, afterEach } from "node:test";
import assert from "node:assert/strict";
import { render } from "preact-render-to-string";

import { html } from "../../../../hqptuner/static/lib/dom.js";
import { BLOCK_WORDS } from "../../../../hqptuner/static/components/faceplate/builders/StationRates.js";
import { StepPage } from "../../../../hqptuner/static/components/faceplate/builders/StationSteps.js";
import { STATION_COPY } from "../../../../hqptuner/static/store/faceplate/builders/station-data.js";
import { runCheck } from "../../../../hqptuner/static/store/faceplate/builders/station-checks.js";
import {
  fieldOf,
  page,
  pick,
  setField,
  setLimits,
} from "../../../../hqptuner/static/store/faceplate/builders/station.js";
import { MODES, MODE_CONTROL } from "../../../../hqptuner/static/store/schema/options.js";
import { effective } from "../../../../hqptuner/static/store/resolve.js";
import { metadata } from "../../../../hqptuner/static/store/signals.js";
import { elements, attr, classes, hasAttr } from "../../support/markup.js";
import { renderTree } from "../../support/vnodeseam.js";
import { every, inside, first, isV, fire as fireNow } from "../../support/rendered/treewalk.js";
import { fire } from "../../support/rendered/drawer-render.js";
import { keyEvent, slider } from "../../support/rendered/outputdrawer.js";
import {
  CHECKED,
  LOADED,
  heard,
  openStation,
  said,
  stationReadings,
  stationWire,
} from "../../support/rendered/stationwire.js";
import { fieldReading } from "../../support/readings.js";
import { ok, quiesce } from "../../support/wire/wire.js";

/** @typedef {import("../../support/wheel.js").VNode} VNode */
/** @typedef {import("../../support/wire/wire.js").StagingWire} StagingWire */

/** @type {{ fetch?: unknown }} */
const env = globalThis;
const REAL_FETCH = env.fetch;

const DAC = "hw:CARD=Dac,DEV=0";
const DOP_MAN = "How DSD reaches the DAC.";
const BITS_MAN = "Where the DAC's noise floor sits.";
const GAIN_MAN = "Evens the level between PCM and DSD.";
const ANY_MAN = "Which DSD rate families the DAC takes.";
const MODE_MAN = "Which format reaches the DAC.";

/** @type {StagingWire} */
let w;

beforeEach(async () => {
  w = stationWire();
  await stationReadings({
    backend: fieldReading("alsa", { choices: [{ value: "alsa", label: "ALSA" }] }),
    pcm_rate: fieldReading("384000"),
    sdm_rate: fieldReading("12288000"),
  });
  metadata.value = {
    settings: {
      output: {
        output_mode: { label: "Mode", tooltip: MODE_MAN },
        dop: { label: "DSD support", tooltip: DOP_MAN },
        dsd_48k: { label: "DSD rates", tooltip: ANY_MAN },
        dac_bits: { label: "DAC bits", tooltip: BITS_MAN },
      },
      volume: { gain_compensation: { label: "PCM gain compensation", tooltip: GAIN_MAN } },
    },
  };
  await openStation();
  setField("alsa_device", DAC);
  setField("pcm_rate", "96000");
  setField("sdm_rate", "6144000");
  page.value = "rates";
});

afterEach(() => {
  env.fetch = REAL_FETCH;
});

/** The Rates step as drawn. */
const stepTree = () => html`<${StepPage} id="rates" />`;

/** The step's elements. */
const step = () => elements(render(stepTree()));

/** The positions of the dial's tier printings carrying `cls`. @param {string} cls */
const tiersWith = (cls) =>
  step()
    .filter((e) => e.name === "g" && attr(e, "data-i") !== undefined && classes(e).includes(cls))
    .map((e) => attr(e, "data-i"));

test("a dial pick writes the builder's copy and never the shared pending buffer", async () => {
  const buffer = effective("pcm_rate");
  await fire(stepTree(), slider("pcm"), "onKeyDown", keyEvent("ArrowRight"));
  await quiesce(w);
  assert.deepEqual([fieldOf("pcm_rate"), effective("pcm_rate") === buffer, w.stages], ["192000", true, []]);
});

test("the dial shows the copy's two limits, not the drawers'", () => {
  assert.deepEqual(tiersWith("sel"), ["1", "7"]);
});

test("the dial hatches the tiers beyond the limits the Connection answer fixed", () => {
  setLimits({ pcm: 192000, sdm: 0 });
  assert.deepEqual(tiersWith("unav"), ["3", "4", "5", "6", "7", "8", "9", "10", "11"]);
});

test("with no limits fixed the dial hatches nothing", () => {
  assert.deepEqual(tiersWith("unav"), []);
});

/** The row of setting `field` on the step. @param {string} field */
const row = (field) => every(step(), "div", "drow").find((e) => attr(e, "data-field") === field);

test("the Rates step carries no DSD support or DSD rates row: they are on Connection", () => {
  assert.deepEqual([row("dsd-dop"), row("dsd-anydsd")], [undefined, undefined]);
});

/** A DSD64 rate of each family, in Hz. */
const DSD64_44 = 64 * 44100;
const DSD64_48 = 64 * 48000;

/** The network station's device the held announcement names. */
const NAA_DEVICE = "naa.local/Dac";

/**
 * Hold `caps` as the announcement the app holds, and put the copy on the network backend with its device.
 *
 * @param {Record<string, unknown>} caps
 */
async function holding(caps) {
  await stationReadings({
    pcm_rate: fieldReading("384000"),
    sdm_rate: fieldReading("12288000"),
    device_caps: { value: caps, readonly: true },
  });
  setField("backend", "network");
  setField("net_device", NAA_DEVICE);
}

/**
 * Let the Connection check answer `answer` for the copy's device.
 *
 * @param {unknown} answer
 */
async function connectionAnswered(answer) {
  heard.answered["/api/station/checks/connection"] = ok({ answer, readback: CHECKED });
  await runCheck("connection", { backend: "alsa", device: DAC });
  await quiesce(w);
}

/** The block's 48kHz DSD line as printed, or null while no block is. */
function line48() {
  const block = every(step(), "ul", "stblock")[0];
  return block ? said(every(inside(block), "li")[2]) : null;
}

/** What the block's 48kHz DSD line reads for `word`. @param {string} word */
const reads = (word) => `${STATION_COPY.rates.block[2]}: ${word}`;

test("no block is printed while no DSD rates are known", () => {
  assert.equal(line48(), null);
});

/** @type {[string, unknown, string][]} */
const CONNECTION_ANSWERS = [
  ["a 48k-family DSD rate", { device: DAC, pcm_rates: [48000], dsd_rates: [DSD64_44, DSD64_48] }, BLOCK_WORDS.yes],
  ["DSD rates, none of the 48k family", { device: DAC, pcm_rates: [48000], dsd_rates: [DSD64_44] }, BLOCK_WORDS.no],
  ["nothing", null, BLOCK_WORDS.nothing],
];

for (const [what, answer, word] of CONNECTION_ANSWERS) {
  test(`the Connection check answering ${what} prints the block, its 48kHz DSD line reading ${word}`, async () => {
    await connectionAnswered(answer);
    assert.equal(line48(), reads(word));
  });
}

/** @type {[string, number[], string][]} */
const HELD_ANNOUNCEMENTS = [
  ["a 48k-family DSD rate", [DSD64_48], BLOCK_WORDS.yes],
  ["DSD rates, none of the 48k family", [DSD64_44], BLOCK_WORDS.no],
  ["no DSD rate", [], BLOCK_WORDS.nothing],
];

for (const [what, dsd, word] of HELD_ANNOUNCEMENTS) {
  test(`the held announcement naming the station's device with ${what} prints the block reading ${word}, nothing sent`, async () => {
    await holding({ device: NAA_DEVICE, pcm_rates: [48000, 352800], dsd_rates: dsd });
    assert.deepEqual([line48(), heard.checks, w.stages], [reads(word), [], []]);
  });
}

test("the held announcement of another device prints no block", async () => {
  await holding({ device: "naa.local/Other", pcm_rates: [48000, 352800], dsd_rates: [DSD64_48] });
  assert.equal(line48(), null);
});

/** The wizard's known DAC bits values, as the manual lists them. */
const KNOWN_BITS = ["20", "19", "18", "16"];

/** The DAC bits · Gain step as drawn. */
const bitsTree = () => html`<${StepPage} id="bits" />`;

/** The control named `label` on the DAC bits · Gain step, by its accessible name. @param {string} label */
const control = (label) =>
  /** @type {import("../../support/markup.js").MarkupElement} */ (
    every(elements(render(bitsTree())), "input").find((e) => attr(e, "aria-label") === label)
  );

/** Open the DAC bits · Gain step on ALSA with the copy sending native DSD or DoP. @param {boolean} dop */
function onBits(dop) {
  setField("alsa_dop", dop ? "1" : "0");
  page.value = "bits";
}

test("the DAC bits step offers each of the manual's known values with one tap, beside the control and its paragraph", () => {
  onBits(false);
  setField("alsa_bits", "18");
  const drawn = elements(render(bitsTree()));
  assert.deepEqual(
    [
      every(drawn, "button", "stknown").map((b) => said(b)),
      attr(control("DAC bits"), "value"),
      said(first(every(drawn, "div", "drow")[0], "div", "man")),
    ],
    [STATION_COPY.bits.values, "18", BITS_MAN],
  );
});

test("a tap on a known value writes it into the copy's backend DAC bits and nothing else", async () => {
  onBits(false);
  const taps = /** @type {VNode[]} */ (renderTree(bitsTree()).seen).filter((v) => isV(v, "button", "stknown"));
  const written = [];
  for (const t of taps) {
    await fireNow(t, "onClick", {});
    await quiesce(w);
    written.push(fieldOf("alsa_bits"));
  }
  assert.deepEqual([written, w.stages], [KNOWN_BITS, []]);
});

test("PCM gain compensation is live with native DSD and grayed with its gray line without it", () => {
  const read = () => [
    hasAttr(control("PCM gain compensation"), "disabled"),
    every(elements(render(bitsTree())), "span", "gr").length,
  ];
  onBits(false);
  const live = read();
  onBits(true);
  assert.deepEqual(
    [live, read()],
    [
      [false, 0],
      [true, 1],
    ],
  );
});

test("a number typed into the PCM gain compensation box writes the copy", async () => {
  onBits(false);
  const box = /** @type {VNode[]} */ (renderTree(bitsTree()).seen).find(
    (v) => v.props?.["aria-label"] === "PCM gain compensation",
  );
  await fireNow(box, "onChange", { currentTarget: { value: "-3" } });
  assert.equal(fieldOf("gain_comp"), "-3");
});

// --- the rate the station's output mode asks ----------------------------------------------------------------------

/** The bands the Rates step's dial takes input on, after setting the copy's output mode to `mode`. @param {string} mode */
function bandsTakingInput(mode) {
  setField("mode", mode);
  return every(step(), "div", "bandsl").map((e) => attr(e, "data-band"));
}

test("on a PCM station the Rates dial takes input on the PCM band only", () => {
  assert.deepEqual(bandsTakingInput("pcm"), ["pcm"]);
});

test("on an SDM station the Rates dial takes input on the SDM band only", () => {
  assert.deepEqual(bandsTakingInput("sdm"), ["sdm"]);
});

test("on an Auto station the Rates dial takes input on both bands", () => {
  assert.deepEqual(bandsTakingInput("auto"), ["pcm", "sdm"]);
});

// --- the Output mode step -----------------------------------------------------------------------------------------

/** The Output mode step's elements. */
const modeStep = () => elements(render(html`<${StepPage} id="mode" />`));

/** The Output mode step's option buttons, in order. */
const modeButtons = () => every(modeStep(), "button").filter((b) => attr(b, "data-v") !== undefined);

test("the Output mode step offers PCM, SDM (DSD) and Auto as the drawer labels them, with the manual's paragraph", () => {
  page.value = "mode";
  assert.deepEqual(
    [modeButtons().map((b) => said(b)), said(first(every(modeStep(), "div", "drow")[0], "div", "man"))],
    [MODE_CONTROL.map(({ label }) => label), MODE_MAN],
  );
});

test("each pick on the Output mode step writes that mode into the copy as the daemon's form names it, sending nothing", async () => {
  page.value = "mode";
  const written = [];
  for (let i = 0; i < MODES.length; i += 1) {
    const options = /** @type {VNode[]} */ (renderTree(html`<${StepPage} id="mode" />`).seen).filter(
      (v) => isV(v, "button") && v.props["data-v"] !== undefined,
    );
    await fireNow(options[i], "onClick", {});
    await quiesce(w);
    written.push(fieldOf("mode"));
  }
  assert.deepEqual([written, w.stages, heard.writes], [MODES.map(({ value }) => value), [], []]);
});

test("the Output mode step opens lit with the mode the station holds", async () => {
  heard.saved = { mode: MODES[1].value };
  await pick(LOADED);
  await quiesce(w);
  page.value = "mode";
  assert.deepEqual(
    every(modeStep(), "button", "on").map((b) => attr(b, "data-v")),
    [MODES[1].value],
  );
});
