// Rendered suite for the Station builder's Connection step, in hqptuner/static/components/faceplate/builders/StationSteps.js.
// When the 48 kHz DSD answer arrives from the user's own action, the Connection check's answer or a USB or I2S pick
// while the held announcement names the station's device, the copy's any-DSD setting follows it: no takes the 48k
// family out, yes puts it in, not announced writes nothing. Opening a station writes nothing, and a pick sends nothing.
//
// Driven at the wire, as station-steps.test.js is. Taps are fired through the vnode seam.
//
// Run: node --import ./tests/js/support/vendor-resolve.js --test tests/js/components/faceplate-builders/station-connection.test.js

import { test, beforeEach, afterEach } from "node:test";
import assert from "node:assert/strict";

import { html } from "../../../../hqptuner/static/lib/dom.js";
import { StepPage } from "../../../../hqptuner/static/components/faceplate/builders/StationSteps.js";
import { OVERVIEW } from "../../../../hqptuner/static/model/builders/builder.js";
import { clearChecks } from "../../../../hqptuner/static/store/faceplate/builders/station-checks.js";
import {
  answers,
  bringUp,
  dirty,
  fieldOf,
  page,
  pick,
  setField,
} from "../../../../hqptuner/static/store/faceplate/builders/station.js";
import { DSD_RATE_FAMILIES } from "../../../../hqptuner/static/store/schema/options.js";
import { body } from "../../../../hqptuner/static/store/faceplate/view.js";
import { renderTree } from "../../support/vnodeseam.js";
import { descend, isV, fire as fireNow } from "../../support/rendered/treewalk.js";
import { fieldReading, seedReadings } from "../../support/readings.js";
import { stagingWire, ok, quiesce } from "../../support/wire/wire.js";

/** @typedef {import("../../support/wheel.js").VNode} VNode */
/** @typedef {import("../../support/wire/wire.js").StagingWire} StagingWire */

/** @type {{ fetch?: unknown }} */
const env = globalThis;
const REAL_FETCH = env.fetch;

const LOADED = "Day";
const CHECKED = { restored: true, unrestored: [] };
const DAC = "hw:CARD=Dac,DEV=0";
const NAA_DEVICE = "naa.local/Dac";

/** The any-DSD values: the 44.1k family only, and the 48k family put in. */
const [WITHOUT_48K, WITH_48K] = DSD_RATE_FAMILIES.map((o) => o.value);

/** A DSD64 rate of each family, in Hz. */
const DSD64_44 = 64 * 44100;
const DSD64_48 = 64 * 48000;

/** @type {StagingWire} */
let w;
/** What the Connection check answers; a test sets it. @type {import("../../support/wire/wire.js").FakeResponse | undefined} */
let answered;
/** The settings the loaded station saved; a test sets them. @type {Record<string, string>} */
let saved = {};
/** Every request that is not a GET, as `METHOD path`, in arrival order. @type {string[]} */
let writes = [];

/** The readings every test starts from, with `extra` beside them. @param {Record<string, unknown>} [extra] */
const readingsWith = (extra = {}) =>
  seedReadings({
    active_preset: { value: LOADED, readonly: true },
    profiles: { value: { options: [{ value: "" }, { value: LOADED }] }, readonly: true },
    backend: fieldReading("alsa", {
      choices: [
        { value: "network", label: "Network Audio" },
        { value: "alsa", label: "ALSA" },
      ],
    }),
    ...extra,
  });

beforeEach(async () => {
  answered = undefined;
  saved = {};
  writes = [];
  clearChecks();
  w = stagingWire({
    routes: (path, opts) => {
      if ((opts.method ?? "GET") !== "GET") writes.push(`${opts.method} ${path}`);
      if (path.startsWith("/api/station/checks/")) return answered;
      if (path === "/api/engine") return ok({ engine: {}, active_config: LOADED });
      return path.startsWith("/api/preset/") ? ok({ name: path, config: saved }) : undefined;
    },
  });
  await readingsWith();
  bringUp.value = false;
  body.value = "station";
  await pick(LOADED);
  await quiesce(w);
  page.value = OVERVIEW;
});

afterEach(() => {
  env.fetch = REAL_FETCH;
});

/** The vnodes of one render of the Connection step. */
const seen = () => /** @type {VNode[]} */ (renderTree(html`<${StepPage} id="connection" />`).seen);

/** Tap a vnode and let the wire settle. @param {VNode | undefined} v */
async function tap(v) {
  await fireNow(v, "onClick", {});
  await quiesce(w);
}

/** The radio vnode of Connection answer `v`. @param {string} v */
const vradio = (v) => {
  const line = seen().find((x) => isV(x, "div", "chline") && x.props["data-v"] === v);
  return descend(line).find((x) => isV(x, "button", "radio"));
};

/** Open the Connection step on ALSA with a device in the copy and its any-DSD set to `anydsd`. @param {string} anydsd */
function onConnection(anydsd) {
  setField("backend", "alsa");
  setField("alsa_device", DAC);
  setField("alsa_anydsd", anydsd);
  page.value = "connection";
}

/**
 * Pick USB or I2S, then let the Connection check answer `answer`.
 *
 * @param {unknown} answer
 */
async function checked(answer) {
  await tap(vradio("usb"));
  answered = ok({ answer, readback: CHECKED });
  await tap(seen().find((v) => v.props?.["data-testid"] === "connection-run"));
}

/** An ALSA DAC's announcement with DSD rates `dsd`. @param {number[]} dsd */
const announcing = (dsd) => ({ device: DAC, pcm_rates: [48000, 352800], dsd_rates: dsd });

test("the Connection check's yes puts the 48k family into the copy's any-DSD, its no takes it out", async () => {
  onConnection(WITHOUT_48K);
  await checked(announcing([DSD64_48]));
  const afterYes = fieldOf("alsa_anydsd");
  await checked(announcing([DSD64_44]));
  assert.deepEqual([afterYes, fieldOf("alsa_anydsd")], [WITH_48K, WITHOUT_48K]);
});

test("a Connection check answering that the device announced nothing writes no any-DSD", async () => {
  onConnection(WITH_48K);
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
async function holding(dsd, anydsd) {
  await readingsWith({
    device_caps: { value: { device: NAA_DEVICE, pcm_rates: [48000, 352800], dsd_rates: dsd }, readonly: true },
  });
  setField("backend", "network");
  setField("net_device", NAA_DEVICE);
  setField("net_anydsd", anydsd);
  page.value = "connection";
}

test("picking USB or I2S with the held announcement's yes or no writes the copy's any-DSD and sends nothing", async () => {
  await holding([DSD64_48], WITHOUT_48K);
  await tap(vradio("usb"));
  const afterYes = fieldOf("net_anydsd");
  await holding([DSD64_44], WITH_48K);
  await tap(vradio("usb"));
  assert.deepEqual([afterYes, fieldOf("net_anydsd"), writes], [WITH_48K, WITHOUT_48K, []]);
});

test("a station opening with the held announcement writes no any-DSD, so its copy opens clean", async () => {
  await readingsWith({
    device_caps: { value: { device: NAA_DEVICE, pcm_rates: [48000, 352800], dsd_rates: [DSD64_48] }, readonly: true },
  });
  saved = { backend: "network", net_device: NAA_DEVICE, net_anydsd: WITHOUT_48K };
  await pick(LOADED);
  await quiesce(w);
  assert.deepEqual(["net_anydsd" in answers.value, dirty.value, writes], [false, false, []]);
});
