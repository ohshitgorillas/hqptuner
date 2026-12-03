// Rendered suite for the Station builder's Backend step (StationSteps.js): its two answers, the direct one and the
// network one, each its label over a second line naming the backends it covers, and no HQPlayer doc sentence. The
// direct answer writes the one local backend the daemon's form lists, the network answer the network backend; the step
// lights the direct answer for any local backend the station holds. A CoreAudio station built through it lists
// CoreAudio's devices on the Device step and saves the CoreAudio backend with the device picked.
//
// Driven at the wire, as station-steps.test.js is: the backends and each backend's devices as served readings, the
// station's save as PUT /api/preset/{name}, its body recorded. Taps and changes are fired through the renderer's vnode
// seam. Every sentence asserted is read from the copy module.
//
// Run: node --import ./tests/js/support/vendor-resolve.js --test tests/js/components/faceplate-builders/station-backend.test.js

import { test, beforeEach, afterEach } from "node:test";
import assert from "node:assert/strict";

import { html } from "../../../../hqptuner/static/lib/dom.js";
import { StepPage } from "../../../../hqptuner/static/components/faceplate/builders/StationSteps.js";
import { STATION_COPY } from "../../../../hqptuner/static/store/faceplate/builders/station-data.js";
import {
  bringUp,
  fieldOf,
  page,
  save,
  setField,
} from "../../../../hqptuner/static/store/faceplate/builders/station.js";
import { bringUpShown } from "../../../../hqptuner/static/store/faceplate/builders/station-checks.js";
import { metadata } from "../../../../hqptuner/static/store/signals.js";
import { attr } from "../../support/markup.js";
import { renderTree } from "../../support/vnodeseam.js";
import { every, inside, first, isV, descend, fire as fireNow } from "../../support/rendered/treewalk.js";
import { openStation, said, stationReadings, stationWire, stepOf, tap } from "../../support/rendered/stationwire.js";
import { fieldReading } from "../../support/readings.js";
import { quiesce } from "../../support/wire/wire.js";

/** @typedef {import("../../support/wheel.js").VNode} VNode */
/** @typedef {import("../../support/wire/wire.js").StagingWire} StagingWire */
/** @typedef {import("../../support/wire/wire.js").FakeRequest} FakeRequest */

/** @type {{ fetch?: unknown }} */
const env = globalThis;
const REAL_FETCH = env.fetch;

/** The backends a Linux daemon's form lists, and a macOS daemon's. */
const LINUX = [
  { value: "network", label: "Network Audio" },
  { value: "alsa", label: "ALSA" },
];
const MAC = [
  { value: "network", label: "Network Audio" },
  { value: "coreaudio", label: "CoreAudio" },
];

/** The CoreAudio devices a macOS daemon's form lists. */
const CORE_DEVICES = [{ value: "3", label: "Dac Two" }];

/** HQPlayer's doc sentence for the backend setting, as the metadata the page serves holds it. */
const BACKEND_MAN = "Specifies the type of output device.";

/** @type {StagingWire} */
let w;
/** The bodies of the saves the store sent, in arrival order. @type {unknown[]} */
let saves = [];

/**
 * Serve a daemon whose form lists `backends`, CoreAudio's devices beside them, and open the loaded station.
 *
 * @param {{ value: string, label: string }[]} backends
 */
async function serve(backends) {
  await stationReadings({
    backend: fieldReading(backends[1].value, { choices: backends }),
    coreaudio_device: fieldReading("", { choices: CORE_DEVICES }),
  });
  await openStation();
  setField("backend", backends[1].value);
}

beforeEach(async () => {
  saves = [];
  w = stationWire();
  const inner = /** @type {(path: string, opts?: FakeRequest) => Promise<unknown>} */ (env.fetch);
  env.fetch = (/** @type {string} */ path, /** @type {FakeRequest} */ opts = {}) => {
    if (opts.method === "PUT") saves.push(opts.body ? JSON.parse(opts.body) : null);
    return inner(path, opts);
  };
  metadata.value = { settings: { output: { backend: { label: "Backend", tooltip: BACKEND_MAN } } } };
  await serve(LINUX);
});

afterEach(() => {
  env.fetch = REAL_FETCH;
});

/** The vnodes of one render of `tree`. @param {Parameters<typeof renderTree>[0]} tree */
const seen = (tree) => /** @type {VNode[]} */ (renderTree(tree).seen);

/** The Backend step's answer lines as drawn. */
const lines = () => every(inside(stepOf("backend")), "div", "chline");

/** The answers lit on the Backend step. */
const lit = () => every(inside(stepOf("backend")), "div", "chline", "cur").map((l) => attr(l, "data-v"));

/** Tap the radio of Backend answer `v` and let the wire settle. @param {string} v */
async function answer(v) {
  const line = seen(html`<${StepPage} id="backend" />`).find((x) => isV(x, "div", "chline") && x.props["data-v"] === v);
  await tap(descend(line).find((x) => isV(x, "button", "radio")));
}

test("the Backend step shows the direct and the network answers, each its label over its second line", () => {
  const { direct, network } = STATION_COPY.backends;
  assert.deepEqual(
    lines().map((l) => [said(first(l, "b")), said(first(l, "span", "s"))]),
    [
      [direct.label, direct.sub],
      [network.label, network.sub],
    ],
  );
});

test("the Backend step prints no HQPlayer doc sentence", () => {
  assert.equal((said(stepOf("backend")) ?? "").includes(BACKEND_MAN), false);
});

test("on a Linux daemon the direct answer writes ALSA and the network answer the network backend", async () => {
  await answer("network");
  const network = fieldOf("backend");
  await answer("direct");
  assert.deepEqual([network, fieldOf("backend")], ["network", "alsa"]);
});

test("a CoreAudio station lights the direct answer", async () => {
  await serve(MAC);
  assert.deepEqual(lit(), ["direct"]);
});

test("on a macOS daemon the direct answer writes CoreAudio, Device lists CoreAudio's devices, and Save sends both", async () => {
  await serve(MAC);
  setField("backend", "network");
  await answer("direct");
  const box = seen(html`<${StepPage} id="device" />`)
    .filter((v) => isV(v, "label", "dw"))
    .flatMap((v) => descend(v))
    .find((v) => v.type === "input");
  await fireNow(box, "onChange", { currentTarget: { checked: true } });
  await save();
  await quiesce(w);
  const sent = /** @type {{ answers: Record<string, string> }} */ (saves[0]).answers;
  assert.deepEqual([sent.backend, sent.coreaudio_device], ["coreaudio", CORE_DEVICES[0].value]);
});

test("the Backend step carries the device line, whose here opens the NAA bring-up", async () => {
  const shown = (said(stepOf("backend")) ?? "").includes(/** @type {string} */ (STATION_COPY.deviceLine[0]));
  await tap(seen(html`<${StepPage} id="backend" />`).find((v) => isV(v, "button", "seemore")));
  assert.deepEqual([shown, bringUp.value, page.value], [true, true, "device"]);
});

/** The walk's nine steps in the owner's order (D-12). */
const NINE = ["name", "backend", "device", "connection", "mode", "rates", "bits", "volume", "hardware"];

test("the Combo paragraph shows on the Backend step and on no other step, its italic kept", () => {
  const combo = STATION_COPY.intro[1].map((x) => (typeof x === "string" ? x : Object.values(x)[0])).join("");
  const italic = /** @type {{ i: string }} */ (STATION_COPY.intro[1].find((x) => typeof x !== "string")).i;
  const p = every(inside(stepOf("backend")), "p").find((e) => said(e) === combo);
  assert.deepEqual(
    [said(p && first(p, "i")), NINE.filter((id) => (said(stepOf(id)) ?? "").includes(combo))],
    [italic, ["backend"]],
  );
});

test("Back in the bring-up opened from the Backend step returns to Backend with the bring-up shut", async () => {
  page.value = "backend";
  await tap(seen(html`<${StepPage} id="backend" />`).find((v) => isV(v, "button", "seemore")));
  await tap(seen(html`<${StepPage} id="device" />`).find((v) => v.props?.["data-testid"] === "bring-up-back"));
  assert.deepEqual([page.value, bringUpShown()], ["backend", false]);
});

// --- WASAPI or ASIO -------------------------------------------------------------------------------------------------

/** The backends a Windows daemon's form lists, in either order. */
const WINDOWS = [
  { value: "network", label: "Network Audio" },
  { value: "wasapi", label: "WASAPI" },
  { value: "asio", label: "ASIO" },
];
const WINDOWS_ASIO_FIRST = [WINDOWS[0], WINDOWS[2], WINDOWS[1]];

/** The driver question's answer list on the Backend step, if drawn. */
const driverList = () =>
  every(inside(stepOf("backend")), "div", "chlist").find((l) => attr(l, "data-ask") === "driver");

/** Tap the radio of driver answer `v` and let the wire settle. @param {string} v */
async function answerDriver(v) {
  const all = seen(html`<${StepPage} id="backend" />`);
  const list = all.find((x) => isV(x, "div", "chlist") && x.props["data-ask"] === "driver");
  const line = descend(list).find((x) => isV(x, "div", "chline") && x.props["data-v"] === v);
  await tap(descend(line).find((x) => isV(x, "button", "radio")));
}

/**
 * On a Windows daemon listing `backends`, answer direct then driver `v`, save, and return the backend the save sent.
 *
 * @param {string} v
 * @param {{ value: string, label: string }[]} backends
 */
async function savedWith(v, backends) {
  await serve(backends);
  await answer("network");
  await answer("direct");
  await answerDriver(v);
  await save();
  await quiesce(w);
  return /** @type {{ answers: Record<string, string> }} */ (saves[0]).answers.backend;
}

test("the direct answer asks WASAPI or ASIO only where the daemon's form lists both", async () => {
  await answer("network");
  await answer("direct");
  const linux = driverList() !== undefined;
  await serve(WINDOWS);
  await answer("network");
  await answer("direct");
  assert.deepEqual([linux, driverList() !== undefined], [false, true]);
});

test("I don't know saves WASAPI, whichever the form lists first", async () => {
  assert.equal(await savedWith("unknown", WINDOWS_ASIO_FIRST), "wasapi");
});

test("ASIO saves ASIO, whichever the form lists first", async () => {
  assert.equal(await savedWith("asio", WINDOWS), "asio");
});

test("the driver question carries the owner's line under its answers", async () => {
  await serve(WINDOWS);
  await answer("network");
  await answer("direct");
  assert.equal((said(stepOf("backend")) ?? "").includes(STATION_COPY.driver.note), true);
});
