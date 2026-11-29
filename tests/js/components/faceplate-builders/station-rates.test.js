// Rendered suite for hqptuner/static/components/faceplate/builders/StationRates.js: the Station builder's Rates step. The
// rate dial is the drawer's own, given the builder's copy as its source: a pick writes the copy and never the shared
// pending buffer, and the tiers beyond the limits the Connection answer fixed are hatched. Beneath it the station
// backend's DSD support and DSD rates rows, bound to the copy. The 48k-family DSD check runs on its button, prints the
// wizard's lines and then the block of what the hardware supports, its verdict as the block's 48kHz DSD line; a no takes
// the 48k family out of the copy's DSD rates, a yes puts it in, and a device that announced nothing writes nothing.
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
import { clearChecks } from "../../../../hqptuner/static/store/faceplate/builders/station-checks.js";
import {
  fieldOf,
  page,
  pick,
  setField,
  setLimits,
} from "../../../../hqptuner/static/store/faceplate/builders/station.js";
import { effective } from "../../../../hqptuner/static/store/resolve.js";
import { DSD_RATE_FAMILIES } from "../../../../hqptuner/static/store/schema/options.js";
import { metadata } from "../../../../hqptuner/static/store/signals.js";
import { elements, attr, text, classes, hasAttr } from "../../support/markup.js";
import { renderTree } from "../../support/vnodeseam.js";
import { every, inside, first, isV, descend, fire as fireNow } from "../../support/rendered/treewalk.js";
import { fire } from "../../support/rendered/drawer-render.js";
import { keyEvent, slider } from "../../support/rendered/outputdrawer.js";
import { fieldReading, seedReadings } from "../../support/readings.js";
import { stagingWire, ok, quiesce } from "../../support/wire/wire.js";

/** @typedef {import("../../support/wheel.js").VNode} VNode */
/** @typedef {import("../../support/wire/wire.js").StagingWire} StagingWire */

/** @type {{ fetch?: unknown }} */
const env = globalThis;
const REAL_FETCH = env.fetch;

const LOADED = "Day";
const DAC = "hw:CARD=Dac,DEV=0";
const DSD48_ROUTE = "/api/station/checks/dsd48";
const CHECKED = { restored: true, unrestored: [] };
const DOP_MAN = "How DSD reaches the DAC.";
const BITS_MAN = "Where the DAC's noise floor sits.";
const GAIN_MAN = "Evens the level between PCM and DSD.";
const ANY_MAN = "Which DSD rate families the DAC takes.";

/** @type {StagingWire} */
let w;
/** What the 48k-family route answers; a test sets it. @type {import("../../support/wire/wire.js").FakeResponse | undefined} */
let answered;
/** The checks' requests in arrival order. @type {{ at: string, body: unknown }[]} */
let checks = [];

beforeEach(async () => {
  answered = undefined;
  checks = [];
  clearChecks();
  const served = /** @type {Record<string, () => import("../../support/wire/wire.js").FakeResponse>} */ ({
    "/api/engine": () => ok({ engine: {}, active_config: LOADED }),
  });
  w = stagingWire({
    routes: (path, opts) => {
      if (!path.startsWith("/api/station/checks/")) {
        return path.startsWith("/api/preset/") ? ok({ name: path, config: {} }) : served[path]?.();
      }
      checks.push({ at: path, body: JSON.parse(String(opts.body)) });
      return answered;
    },
  });
  await seedReadings({
    active_preset: { value: LOADED, readonly: true },
    profiles: { value: { options: [{ value: "" }, { value: LOADED }] }, readonly: true },
    backend: fieldReading("alsa", { choices: [{ value: "alsa", label: "ALSA" }] }),
    pcm_rate: fieldReading("384000"),
    sdm_rate: fieldReading("12288000"),
  });
  metadata.value = {
    settings: {
      output: {
        dop: { label: "DSD support", tooltip: DOP_MAN },
        dsd_48k: { label: "DSD rates", tooltip: ANY_MAN },
        dac_bits: { label: "DAC bits", tooltip: BITS_MAN },
      },
      volume: { gain_compensation: { label: "PCM gain compensation", tooltip: GAIN_MAN } },
    },
  };
  await pick(LOADED);
  await quiesce(w);
  setField("backend", "alsa");
  setField("alsa_device", DAC);
  setField("pcm_rate", "96000");
  setField("sdm_rate", "6144000");
  page.value = "rates";
});

afterEach(() => {
  env.fetch = REAL_FETCH;
});

/** What a reader sees inside an element. @param {import("../../support/markup.js").MarkupElement | undefined} e */
const said = (e) => (e ? text(e) : null);

/** The Rates step as drawn. */
const stepTree = () => html`<${StepPage} id="rates" />`;

/** The vnodes of one render of the Rates step. */
const seen = () => /** @type {VNode[]} */ (renderTree(stepTree()).seen);

/** The step's elements. */
const step = () => elements(render(stepTree()));

/** The positions of the dial's tier printings carrying `cls`. @param {string} cls */
const tiersWith = (cls) =>
  step()
    .filter((e) => e.name === "g" && attr(e, "data-i") !== undefined && classes(e).includes(cls))
    .map((e) => attr(e, "data-i"));

/** The vnode carrying test id `id`. @param {string} id */
const vtest = (id) => seen().find((v) => v.props?.["data-testid"] === id);

/** The vnode of the segment button of row `field` holding value `v`. @param {string} field @param {string} v */
const vseg = (field, v) => {
  const row = seen().find((x) => isV(x, "div", "drow") && x.props["data-field"] === field);
  return descend(row).find((x) => x.type === "button" && x.props["data-v"] === v);
};

/**
 * Tap the 48k-family check's button with the daemon answering `answer`, and let the wire go quiet.
 *
 * @param {unknown} answer
 */
async function runDsd48(answer) {
  answered = ok({ answer, readback: CHECKED });
  await fireNow(vtest("dsd48-run"), "onClick", {});
  await quiesce(w);
}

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

test("the station backend's DSD support and DSD rates rows show their paragraphs, lit as the copy holds them", () => {
  setField("alsa_dop", "1");
  setField("alsa_anydsd", DSD_RATE_FAMILIES[0].value);
  const lit = (/** @type {string} */ field) => every(inside(row(field)), "button", "on").map((b) => attr(b, "data-v"));
  assert.deepEqual(
    [
      lit("dsd-dop"),
      lit("dsd-anydsd"),
      said(first(row("dsd-dop"), "div", "man")),
      said(first(row("dsd-anydsd"), "div", "man")),
    ],
    [["1"], [DSD_RATE_FAMILIES[0].value], DOP_MAN, ANY_MAN],
  );
});

test("a tap on a DSD support or DSD rates option writes the copy and nothing else", async () => {
  await fireNow(vseg("dsd-dop", "1"), "onClick", {});
  await fireNow(vseg("dsd-anydsd", DSD_RATE_FAMILIES[1].value), "onClick", {});
  await quiesce(w);
  assert.deepEqual([fieldOf("alsa_dop"), fieldOf("alsa_anydsd"), w.stages], ["1", DSD_RATE_FAMILIES[1].value, []]);
});

test("the 48k-family check runs on its button for the copy's backend and device and prints the wizard's lines", async () => {
  await runDsd48("no");
  assert.deepEqual(
    [checks, every(step(), "p", "stline").map((p) => said(p))],
    [
      [{ at: DSD48_ROUTE, body: { backend: "alsa", device: DAC } }],
      [STATION_COPY.connection.running, STATION_COPY.connection.got],
    ],
  );
});

test("no block is printed before the verdict", () => {
  assert.deepEqual(every(step(), "ul", "stblock"), []);
});

test("after the verdict the wizard's block of what the hardware supports is printed, the verdict as its 48kHz DSD line", async () => {
  await runDsd48("yes");
  const block = every(step(), "ul", "stblock")[0];
  const lines = every(inside(block), "li").map((l) => said(l) ?? "");
  assert.deepEqual(
    [lines.length, lines.map((l, i) => l.startsWith(STATION_COPY.rates.block[i])), lines[2].endsWith(BLOCK_WORDS.yes)],
    [STATION_COPY.rates.block.length, STATION_COPY.rates.block.map(() => true), true],
  );
});

test("a no takes the 48k family out of the copy's DSD rates and a yes puts it in", async () => {
  setField("alsa_anydsd", DSD_RATE_FAMILIES[1].value);
  await runDsd48("no");
  const afterNo = fieldOf("alsa_anydsd");
  await runDsd48("yes");
  assert.deepEqual([afterNo, fieldOf("alsa_anydsd")], [DSD_RATE_FAMILIES[0].value, DSD_RATE_FAMILIES[1].value]);
});

test("a device that announced nothing writes nothing and says so on the block's 48kHz DSD line", async () => {
  setField("alsa_anydsd", DSD_RATE_FAMILIES[1].value);
  await runDsd48("nothing");
  const lines = every(inside(every(step(), "ul", "stblock")[0]), "li").map((l) => said(l) ?? "");
  assert.deepEqual(
    [fieldOf("alsa_anydsd"), lines[2].endsWith(BLOCK_WORDS.nothing)],
    [DSD_RATE_FAMILIES[1].value, true],
  );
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
