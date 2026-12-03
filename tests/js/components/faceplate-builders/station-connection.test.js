// Rendered suite for the Station builder's Connection step, in hqptuner/static/components/faceplate/builders/StationSteps.js.
// The step offers the wizard's three answers. A pick only selects and sends the daemon nothing: coax and Toslink fix
// the limits themselves, coax settling DSD64 via DoP and so writing DoP on; USB or I2S takes them from the held
// announcement when it names the station's device, and the Connection check runs on its button for the rest. The step
// carries the station backend's DSD support and DSD rates rows with the manual's paragraphs. When the 48 kHz DSD answer
// arrives from the user's own action, the Connection check's answer or a USB or I2S pick while the held announcement
// names the station's device, the copy's any-DSD setting follows it: no takes the 48k family out, yes puts it in, not
// announced writes nothing. Opening a station writes nothing.
//
// Driven at the wire, as station-steps.test.js is. Taps are fired through the vnode seam. Every sentence asserted is
// read from the copy module, never retyped.
//
// Run: node --import ./tests/js/support/vendor-resolve.js --test tests/js/components/faceplate-builders/station-connection.test.js

import { test, beforeEach, afterEach } from "node:test";
import assert from "node:assert/strict";

import { html } from "../../../../hqptuner/static/lib/dom.js";
import { StepPage } from "../../../../hqptuner/static/components/faceplate/builders/StationSteps.js";
import { STATION_COPY } from "../../../../hqptuner/static/store/faceplate/builders/station-data.js";
import {
  answers,
  dirty,
  discardCopy,
  fieldOf,
  limits,
  page,
  pick,
  setField,
} from "../../../../hqptuner/static/store/faceplate/builders/station.js";
import { DSD_RATE_FAMILIES } from "../../../../hqptuner/static/store/schema/options.js";
import { metadata } from "../../../../hqptuner/static/store/signals.js";
import { attr } from "../../support/markup.js";
import { renderTree } from "../../support/vnodeseam.js";
import { every, inside, first, isV, descend, fire as fireNow } from "../../support/rendered/treewalk.js";
import {
  CHECKED,
  LOADED,
  heard,
  openStation,
  printed,
  said,
  stationReadings,
  stationWire,
  stepOf,
  tap,
  tapHeld,
} from "../../support/rendered/stationwire.js";
import { fieldReading } from "../../support/readings.js";
import { ok, quiesce } from "../../support/wire/wire.js";

/** @typedef {import("../../support/wheel.js").VNode} VNode */
/** @typedef {import("../../support/wire/wire.js").StagingWire} StagingWire */

/** @type {{ fetch?: unknown }} */
const env = globalThis;
const REAL_FETCH = env.fetch;

/** The manual's paragraphs for DSD support and DSD rates, as the metadata the page serves holds them. */
const DOP_MAN = "How DSD reaches the DAC.";
const ANY_MAN = "Which DSD rate families the DAC takes.";

/** The any-DSD values: the 44.1k family only, and the 48k family put in. */
const [WITHOUT_48K, WITH_48K] = DSD_RATE_FAMILIES.map((o) => o.value);

/** A DSD64 rate of each family, in Hz. */
const DSD64_44 = 64 * 44100;
const DSD64_48 = 64 * 48000;

/** @type {StagingWire} */
let w;

/** The readings every test starts from, with `extra` beside them. @param {Record<string, unknown>} [extra] */
const readingsWith = (extra = {}) =>
  stationReadings({
    backend: fieldReading("alsa", {
      choices: [
        { value: "network", label: "Network Audio" },
        { value: "alsa", label: "ALSA" },
      ],
    }),
    ...extra,
  });

beforeEach(async () => {
  w = stationWire();
  await readingsWith();
  metadata.value = {
    settings: {
      output: { dop: { label: "DSD support", tooltip: DOP_MAN }, dsd_48k: { label: "DSD rates", tooltip: ANY_MAN } },
    },
  };
  await openStation();
});

afterEach(() => {
  env.fetch = REAL_FETCH;
});

/** The vnodes of one render of the Connection step. */
const seen = () => /** @type {VNode[]} */ (renderTree(html`<${StepPage} id="connection" />`).seen);

/** The vnode on the Connection step carrying test id `tid`. @param {string} tid */
const vtest = (tid) => seen().find((v) => v.props?.["data-testid"] === tid);

/** The radio vnode of Connection answer `v`. @param {string} v */
const vradio = (v) => {
  const line = seen().find((x) => isV(x, "div", "chline") && x.props["data-v"] === v);
  return descend(line).find((x) => isV(x, "button", "radio"));
};

const CONNECTION_ROUTE = "/api/station/checks/connection";
const DAC = "hw:CARD=Dac,DEV=0";

/** What a DAC announces: PCM to 8x through the 44.1k member of 8x, DSD to DSD128. */
const ANNOUNCED = {
  device: DAC,
  pcm_rates: [44100, 48000, 88200, 96000, 176400, 192000, 352800],
  dsd_rates: [2822400, 3072000, 5644800, 6144000],
};

/** Open the Connection step on ALSA with a device in the copy. */
function onConnection() {
  setField("backend", "alsa");
  setField("alsa_device", DAC);
  page.value = "connection";
}

test("the Connection step offers the owner's three answers, each its label over its line", () => {
  onConnection();
  const { usb, coax, toslink } = STATION_COPY.connection.answers;
  assert.deepEqual(
    every(inside(stepOf("connection")), "div", "chline").map((l) => [
      attr(l, "data-v"),
      said(first(l, "b")),
      said(first(l, "span", "s")),
    ]),
    [
      ["usb", usb.label, usb.sub],
      ["coax", coax.label, coax.sub],
      ["toslink", toslink.label, toslink.sub],
    ],
  );
});

test("coax and Toslink fix the limits themselves, writing them as the copy's rates and hatching beyond them", async () => {
  onConnection();
  await tap(vradio("coax"));
  const coax = [limits.value, fieldOf("pcm_rate"), fieldOf("sdm_rate")];
  await tap(vradio("toslink"));
  assert.deepEqual(
    [coax, [limits.value, fieldOf("pcm_rate")], heard.checks],
    [
      [{ pcm: 4 * 48000, sdm: 64 * 48000 }, String(4 * 48000), String(64 * 48000)],
      [{ pcm: 2 * 48000, sdm: 0 }, String(2 * 48000)],
      [],
    ],
  );
});

/** The Connection check's button vnode. */
const vcheck = () => vtest("connection-run");

test("picking USB or I2S only selects it: no check, no limits, nothing sent, the check's button under it", async () => {
  onConnection();
  await tap(vradio("usb"));
  const step = stepOf("connection");
  assert.deepEqual(
    [
      every(inside(step), "div", "chline", "cur").map((l) => attr(l, "data-v")),
      every(inside(step), "button")
        .filter((b) => attr(b, "data-testid") === "connection-run")
        .map((b) => said(b)),
      [heard.checks, heard.writes, limits.value, fieldOf("pcm_rate")],
    ],
    [["usb"], [STATION_COPY.connection.check], [[], [], {}, ""]],
  );
});

test("the Connection check's button is drawn only with the USB or I2S answer", async () => {
  onConnection();
  const unanswered = vcheck();
  await tap(vradio("coax"));
  const coax = vcheck();
  assert.deepEqual([unanswered, coax], [undefined, undefined]);
});

test("the Connection check runs on its button for the copy's device and its answer sets the limits", async () => {
  onConnection();
  await tap(vradio("usb"));
  const during = await tapHeld(vcheck, CONNECTION_ROUTE, ANNOUNCED);
  assert.deepEqual(
    [heard.checks, during, printed("connection"), limits.value, fieldOf("pcm_rate"), fieldOf("sdm_rate")],
    [
      [{ at: CONNECTION_ROUTE, body: { backend: "alsa", device: DAC } }],
      [STATION_COPY.connection.checking],
      [STATION_COPY.connection.checking, STATION_COPY.connection.got],
      { pcm: 8 * 48000, sdm: 128 * 48000 },
      String(8 * 48000),
      String(128 * 48000),
    ],
  );
});

test("a device that announced nothing fixes nothing, and clears the limits a earlier answer fixed", async () => {
  onConnection();
  await tap(vradio("toslink"));
  await tap(vradio("usb"));
  await tapHeld(vcheck, CONNECTION_ROUTE, null);
  assert.deepEqual([limits.value, fieldOf("pcm_rate")], [{}, String(2 * 48000)]);
});

/** The network station's device and the announcement the app holds for it. */
const NAA_DEVICE = "naa.local/Dac";
const NAA_ANNOUNCED = { device: NAA_DEVICE, pcm_rates: [44100, 48000, 352800], dsd_rates: [6144000] };

/** Hold `caps` as the announcement the app holds, and put the copy on the network backend with its device. @param {Record<string, unknown>} caps */
async function holding(caps) {
  await stationReadings({
    device_caps: { value: caps, readonly: true },
  });
  setField("backend", "network");
  setField("net_device", NAA_DEVICE);
  page.value = "connection";
}

test("picking USB or I2S with the held announcement naming the station's device sets its limits and sends nothing", async () => {
  await holding(NAA_ANNOUNCED);
  await tap(vradio("usb"));
  assert.deepEqual(
    [heard.checks, heard.writes, limits.value, fieldOf("pcm_rate"), fieldOf("sdm_rate")],
    [[], [], { pcm: 8 * 48000, sdm: 128 * 48000 }, String(8 * 48000), String(128 * 48000)],
  );
});

test("picking USB or I2S with another device's announcement fixes no limits", async () => {
  await holding({ ...NAA_ANNOUNCED, device: "naa.local/Other" });
  await tap(vradio("usb"));
  assert.deepEqual([heard.checks, heard.writes, limits.value], [[], [], {}]);
});

// --- the DSD rows ------------------------------------------------------------------------------------------------

/** The row of setting `field` on the Connection step. @param {string} field */
const row = (field) => every(inside(stepOf("connection")), "div", "drow").find((e) => attr(e, "data-field") === field);

/** The vnode of the segment button of row `field` holding value `v`. @param {string} field @param {string} v */
const vseg = (field, v) => {
  const at = seen().find((x) => isV(x, "div", "drow") && x.props["data-field"] === field);
  return descend(at).find((x) => x.type === "button" && x.props["data-v"] === v);
};

test("the station backend's DSD support and DSD rates rows show on Connection with their paragraphs, lit as the copy holds them", () => {
  onConnection();
  setField("alsa_dop", "1");
  setField("alsa_anydsd", WITHOUT_48K);
  const lit = (/** @type {string} */ field) => every(inside(row(field)), "button", "on").map((b) => attr(b, "data-v"));
  assert.deepEqual(
    [
      lit("dsd-dop"),
      lit("dsd-anydsd"),
      said(first(row("dsd-dop"), "div", "man")),
      said(first(row("dsd-anydsd"), "div", "man")),
    ],
    [["1"], [WITHOUT_48K], DOP_MAN, ANY_MAN],
  );
});

test("a tap on a DSD support or DSD rates option on Connection writes the copy and nothing else", async () => {
  onConnection();
  await fireNow(vseg("dsd-dop", "1"), "onClick", {});
  await fireNow(vseg("dsd-anydsd", WITH_48K), "onClick", {});
  await quiesce(w);
  assert.deepEqual([fieldOf("alsa_dop"), fieldOf("alsa_anydsd"), w.stages, heard.writes], ["1", WITH_48K, [], []]);
});

test("picking coax settles DSD64 via DoP: it writes DoP on in the copy and sends nothing", async () => {
  onConnection();
  setField("alsa_dop", "0");
  await tap(vradio("coax"));
  assert.deepEqual([fieldOf("alsa_dop"), heard.checks, heard.writes], ["1", [], []]);
});

// --- the any-DSD setting follows the 48 kHz DSD answer -------------------------------------------------------

/**
 * Pick USB or I2S, then let the Connection check answer `answer`.
 *
 * @param {unknown} answer
 */
async function checked(answer) {
  await tap(vradio("usb"));
  heard.answered[CONNECTION_ROUTE] = ok({ answer, readback: CHECKED });
  await tap(vcheck());
}

/** An ALSA DAC's announcement with DSD rates `dsd`. @param {number[]} dsd */
const announcing = (dsd) => ({ device: DAC, pcm_rates: [48000, 352800], dsd_rates: dsd });

test("the Connection check's yes puts the 48k family into the copy's any-DSD, its no takes it out", async () => {
  onConnection();
  setField("alsa_anydsd", WITHOUT_48K);
  await checked(announcing([DSD64_48]));
  const afterYes = fieldOf("alsa_anydsd");
  await checked(announcing([DSD64_44]));
  assert.deepEqual([afterYes, fieldOf("alsa_anydsd")], [WITH_48K, WITHOUT_48K]);
});

test("a Connection check answering that the device announced nothing writes no any-DSD", async () => {
  onConnection();
  setField("alsa_anydsd", WITH_48K);
  await checked(null);
  assert.equal(fieldOf("alsa_anydsd"), WITH_48K);
});

/**
 * Hold an announcement naming the network station's device with DSD rates `dsd`, and open the Connection step on it with
 * its any-DSD set to `anydsd`.
 *
 * @param {number[]} dsd
 * @param {string} anydsd
 */
async function holdingDsd(dsd, anydsd) {
  await readingsWith({
    device_caps: { value: { device: NAA_DEVICE, pcm_rates: [48000, 352800], dsd_rates: dsd }, readonly: true },
  });
  setField("backend", "network");
  setField("net_device", NAA_DEVICE);
  setField("net_anydsd", anydsd);
  page.value = "connection";
}

test("picking USB or I2S with the held announcement's yes or no writes the copy's any-DSD and sends nothing", async () => {
  await holdingDsd([DSD64_48], WITHOUT_48K);
  await tap(vradio("usb"));
  const afterYes = fieldOf("net_anydsd");
  await holdingDsd([DSD64_44], WITH_48K);
  await tap(vradio("usb"));
  assert.deepEqual([afterYes, fieldOf("net_anydsd"), heard.writes], [WITH_48K, WITHOUT_48K, []]);
});

test("a station opening with the held announcement writes no any-DSD, so its copy opens clean", async () => {
  await readingsWith({
    device_caps: { value: { device: NAA_DEVICE, pcm_rates: [48000, 352800], dsd_rates: [DSD64_48] }, readonly: true },
  });
  heard.saved = { backend: "network", net_device: NAA_DEVICE, net_anydsd: WITHOUT_48K };
  await pick(LOADED);
  await quiesce(w);
  assert.deepEqual(["net_anydsd" in answers.value, dirty.value, heard.writes], [false, false, []]);
});

// --- a check answer that lands late ------------------------------------------------------------------------------

test("a Connection answer that lands after another answer was picked writes nothing", async () => {
  onConnection();
  await tap(vradio("usb"));
  await tapHeld(vcheck, CONNECTION_ROUTE, ANNOUNCED, () => fireNow(vradio("coax"), "onClick", {}));
  assert.deepEqual([limits.value, fieldOf("pcm_rate")], [{ pcm: 4 * 48000, sdm: 64 * 48000 }, String(4 * 48000)]);
});

test("a Connection answer that lands after Discard writes nothing into the reset copy", async () => {
  onConnection();
  await tap(vradio("usb"));
  await tapHeld(vcheck, CONNECTION_ROUTE, ANNOUNCED, () => discardCopy());
  assert.deepEqual([limits.value, fieldOf("pcm_rate")], [{}, ""]);
});

test("a Connection answer that lands after another station was picked writes nothing into its copy", async () => {
  onConnection();
  await tap(vradio("usb"));
  await tapHeld(vcheck, CONNECTION_ROUTE, ANNOUNCED, () => pick(LOADED));
  assert.deepEqual([limits.value, fieldOf("pcm_rate")], [{}, ""]);
});
