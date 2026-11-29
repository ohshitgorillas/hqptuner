// Rendered suite for hqptuner/static/components/faceplate/builders/StationBuilder.js and StationSteps.js: the Station
// builder's rail and its step pages. The rail lists Overview then the ten steps, each with its title and its reading,
// a skipped step in the skip style reading Skipped; a tap opens any entry's page in any order. A step page shows its
// title row with its count and close, the wizard's question as its guide line (none while the step is skipped), then Back and
// Next, Next reading Review on the last step and returning to the Overview.
//
// Driven at the wire, as station.test.js is: the stations and the loaded one as readings, each station's saved settings
// on /api/preset/{name}. The page showing and the copy's answers are the store's `page`, `setField`, `typed`. Taps are
// fired through the renderer's vnode seam, since render-to-string fires no events. Every sentence asserted is read from
// the copy module, never retyped.
//
// Run: node --import ./tests/js/support/vendor-resolve.js --test tests/js/components/faceplate-builders/station-steps.test.js

import { test, beforeEach, afterEach } from "node:test";
import assert from "node:assert/strict";
import { render } from "preact-render-to-string";

import { html } from "../../../../hqptuner/static/lib/dom.js";
import { StationPage, StationRail } from "../../../../hqptuner/static/components/faceplate/builders/StationBuilder.js";
import { StepPage } from "../../../../hqptuner/static/components/faceplate/builders/StationSteps.js";
import { OVERVIEW } from "../../../../hqptuner/static/model/builders/builder.js";
import { STEP_IDS } from "../../../../hqptuner/static/model/builders/station.js";
import { STATION_COPY } from "../../../../hqptuner/static/store/faceplate/builders/station-data.js";
import { DISCOVERY } from "../../../../hqptuner/static/store/schema/options.js";
import {
  bringUp,
  discardCopy,
  fieldOf,
  limits,
  page,
  pick,
  setField,
  typed,
} from "../../../../hqptuner/static/store/faceplate/builders/station.js";
import { clearChecks, include } from "../../../../hqptuner/static/store/faceplate/builders/station-checks.js";
import { metadata } from "../../../../hqptuner/static/store/signals.js";
import { body, openPopover } from "../../../../hqptuner/static/store/faceplate/view.js";
import { elements, attr, text, classes, hasAttr } from "../../support/markup.js";
import { renderTree } from "../../support/vnodeseam.js";
import { every, inside, first, isV, descend, fire as fireNow } from "../../support/rendered/treewalk.js";
import { fieldReading, heldReply, seedReadings } from "../../support/readings.js";
import { stagingWire, ok, quiesce } from "../../support/wire/wire.js";

/** @typedef {import("../../support/wheel.js").VNode} VNode */
/** @typedef {import("../../support/wire/wire.js").StagingWire} StagingWire */

/** @type {{ fetch?: unknown }} */
const env = globalThis;
const REAL_FETCH = env.fetch;

const LOADED = "Day";

/** The backends the daemon's form lists. */
const BACKENDS = [
  { value: "network", label: "Network Audio" },
  { value: "alsa", label: "ALSA" },
];

/** The manual's paragraph for the backend setting, as the metadata the page serves holds it. */
const BACKEND_MAN = "Where the sound is sent.";

/** The manual's paragraphs for DAC bits and PCM gain compensation. */
const BITS_MAN = "Where the DAC's noise floor sits.";
const GAIN_MAN = "Evens the level between PCM and DSD.";

/** The manual's paragraph for Discovery. */
const DISCOVERY_MAN = "How the daemon finds NAAs.";

/** @type {StagingWire} */
let w;

/** What each check route answers; a test sets it. @type {Record<string, import("../../support/wire/wire.js").FakeResponse | Promise<import("../../support/wire/wire.js").FakeResponse>>} */
let answered = {};
/** The checks' requests in arrival order. @type {{ at: string, body: unknown }[]} */
let checks = [];
/** Every request that is not a GET, as `METHOD path`, in arrival order. @type {string[]} */
let writes = [];

beforeEach(async () => {
  answered = {};
  checks = [];
  writes = [];
  clearChecks();
  w = stagingWire({
    routes: (path, opts) => {
      if ((opts.method ?? "GET") !== "GET") writes.push(`${opts.method} ${path}`);
      if (path.startsWith("/api/station/checks/")) {
        checks.push({ at: path, body: opts.body ? JSON.parse(opts.body) : null });
        return answered[path];
      }
      if (path === "/api/engine") return ok({ engine: {}, active_config: LOADED });
      if (!path.startsWith("/api/preset/")) return undefined;
      return ok({ name: path, config: {} });
    },
  });
  await seedReadings({
    active_preset: { value: LOADED, readonly: true },
    profiles: { value: { options: [{ value: "" }, { value: LOADED }] }, readonly: true },
    backend: fieldReading("alsa", { choices: BACKENDS }),
  });
  metadata.value = {
    settings: {
      output: {
        backend: { label: "Backend", tooltip: BACKEND_MAN },
        ipv6: { label: "Discovery", tooltip: DISCOVERY_MAN },
        dac_bits: { label: "DAC bits", tooltip: BITS_MAN },
        dop: { label: "DSD support", tooltip: "" },
      },
      volume: { gain_compensation: { label: "PCM gain compensation", tooltip: GAIN_MAN } },
    },
  };
  bringUp.value = false;
  body.value = "station";
  await pick(LOADED);
  await quiesce(w);
  page.value = OVERVIEW;
  setField("backend", "alsa");
});

afterEach(() => {
  env.fetch = REAL_FETCH;
});

/** @type {Record<string, string>} */
const ENTITY = { quot: '"', "#39": "'", lt: "<", gt: ">", amp: "&" };

/** What a reader sees inside an element, the renderer's entities decoded. @param {import("../../support/markup.js").MarkupElement | undefined} e */
const said = (e) => (e ? text(e).replace(/&(quot|#39|lt|gt|amp);/g, (_, k) => ENTITY[k]) : null);

/** The rail's entries, in document order. */
const entries = () => every(elements(render(html`<${StationRail} />`)), "button", "st");

/** The vnodes of one render of `tree`. @param {Parameters<typeof renderTree>[0]} tree */
const seen = (tree) => /** @type {VNode[]} */ (renderTree(tree).seen);

/** Tap a vnode and let the wire settle. @param {VNode | undefined} v */
async function tap(v) {
  await fireNow(v, "onClick", {});
  await quiesce(w);
}

/** The rail's entry vnode for step `id`. @param {string} id */
const vEntry = (id) =>
  seen(html`<${StationRail} />`).find((v) => isV(v, "button", "st") && v.props["data-stage"] === id);

/** The step page as drawn for `id`. @param {string} id */
const stepOf = (id) => every(elements(render(html`<${StepPage} id=${id} />`)), "div", "pbstepp")[0];

/** The step page's Back and Next vnodes. @param {string} id */
const vnav = (id) => {
  const nav = seen(html`<${StepPage} id=${id} />`).find((v) => isV(v, "div", "pbnav"));
  const [back, next] = descend(nav).filter((v) => v.type === "button");
  return { back, next };
};

test("the rail lists Overview then the ten steps, each with its title", () => {
  assert.deepEqual(
    entries().map((e) => [attr(e, "data-stage"), said(first(e, "span", "n"))]),
    [[OVERVIEW, STATION_COPY.overview], ...STEP_IDS.map((id) => [id, STATION_COPY.steps[id].title])],
  );
});

test("each step reads its answer on the rail and a skipped one reads Skipped in the skip style", () => {
  setField("net_ipv6", "0");
  const row = (/** @type {string} */ id) => {
    const e = entries().find((x) => attr(x, "data-stage") === id);
    return [said(first(e, "span", "v")), classes(/** @type {never} */ (e)).includes("skip")];
  };
  assert.deepEqual(
    [row("backend"), row("ipv6"), row("usb")],
    [
      [BACKENDS[1].label, false],
      [STATION_COPY.skipped, true],
      [STATION_COPY.skipped, true],
    ],
  );
});

test("a tap on any rail entry opens its page, in any order", async () => {
  const opened = [];
  for (const id of ["hardware", "device", "name"]) {
    await tap(vEntry(id));
    opened.push(page.value);
  }
  assert.deepEqual(opened, ["hardware", "device", "name"]);
});

test("the body shows the page the rail opened, a step page naming its step", async () => {
  await tap(vEntry("device"));
  const out = elements(render(html`<${StationPage} />`));
  assert.deepEqual(
    every(out, "div", "pbstepp").map((e) => attr(e, "data-step")),
    ["device"],
  );
});

test("a step page shows its title, its place in the walk and the wizard's question as its guide", () => {
  const step = stepOf("backend");
  assert.deepEqual(
    [said(first(step, "span", "t")), said(first(step, "span", "pbn")), said(first(step, "p", "pbguide"))],
    [STATION_COPY.steps.backend.title, STATION_COPY.stepOf(2, STEP_IDS.length), STATION_COPY.steps.backend.guide],
  );
});

test("a skipped step's page prints no line saying it was skipped", () => {
  const step = stepOf("ipv6");
  assert.deepEqual(
    [every(inside(step), "p", "pbguide").length, every(inside(step), "div", "pbsrows").map((r) => said(r))],
    [0, [""]],
  );
});

test("Next from Device lands past a skipped IPv6 and USB listings on Connection, and Back returns", async () => {
  await tap(vnav("device").next);
  const forward = page.value;
  await tap(vnav("connection").back);
  assert.deepEqual([forward, page.value], ["connection", "device"]);
});

test("the last step's Next reads Review and returns to the Overview", async () => {
  const label = said(every(inside(stepOf("hardware")), "button").find((b) => said(b) === STATION_COPY.review));
  await tap(vnav("hardware").next);
  assert.deepEqual([label, page.value], [STATION_COPY.review, OVERVIEW]);
});

test("the title row's close returns to the chain", async () => {
  const row = seen(html`<${StepPage} id="name" />`).find((v) => isV(v, "div", "btitle"));
  await tap(descend(row).find((v) => v.type === "button"));
  assert.equal(body.value, "chain");
});

/** The Name step's input vnode. @param {Parameters<typeof renderTree>[0]} tree */
const vinput = (tree) => seen(tree).find((v) => isV(v, "input", "bnin"));

test("the Name step holds the name window over the copy's Name, and typing reaches it", async () => {
  typed.value = "Den";
  const shown = attr(first(stepOf("name"), "input", "bnin"), "value");
  const target = { value: "Study" };
  await fireNow(vinput(html`<${StepPage} id="name" />`), "onInput", { target, currentTarget: target });
  assert.deepEqual([shown, typed.value], ["Den", "Study"]);
});

test("the Name step shows the wizard's tips and its device line, whose here opens the NAA bring-up", async () => {
  const man = said(first(stepOf("name"), "div", "man")) ?? "";
  const here = seen(html`<${StepPage} id="name" />`).find((v) => isV(v, "button", "seemore"));
  await tap(here);
  assert.deepEqual(
    [
      man.includes(/** @type {string} */ (STATION_COPY.nameTips[1])),
      man.includes(/** @type {string} */ (STATION_COPY.deviceLine[0])),
      bringUp.value,
      page.value,
    ],
    [true, true, true, "device"],
  );
});

test("the Backend step offers the wizard's two answers over the daemon's own backend options", () => {
  const lines = every(inside(stepOf("backend")), "div", "chline");
  assert.deepEqual(
    lines.map((l) => [attr(l, "data-v"), said(first(l, "span", "chn"))]),
    [
      [BACKENDS[0].value, STATION_COPY.backends.network],
      [BACKENDS[1].value, STATION_COPY.backends.alsa],
    ],
  );
});

test("the Backend step lights the copy's backend and sets the manual's paragraph for it beside the lines", () => {
  const step = stepOf("backend");
  const lit = every(inside(step), "div", "chline", "cur").map((l) => attr(l, "data-v"));
  assert.deepEqual([lit, said(first(step, "div", "man"))], [[BACKENDS[1].value], BACKEND_MAN]);
});

test("a tap on a backend line writes that backend into the copy and lights it", async () => {
  const lines = seen(html`<${StepPage} id="backend" />`).filter((v) => isV(v, "div", "chline"));
  const radio = descend(lines[0]).find((v) => isV(v, "button", "radio"));
  await tap(radio);
  const lit = every(inside(stepOf("backend")), "div", "chline", "cur").map((l) => attr(l, "data-v"));
  assert.deepEqual([fieldOf("backend"), lit], [BACKENDS[0].value, [BACKENDS[0].value]]);
});

test("a backend tap writes nothing but the copy", async () => {
  const lines = seen(html`<${StepPage} id="backend" />`).filter((v) => isV(v, "div", "chline"));
  await tap(descend(lines[0]).find((v) => isV(v, "button", "radio")));
  assert.deepEqual(w.stages, []);
});

const CHECKED = { restored: true, unrestored: [] };
const NAA = "naa: Dac";
const IPV6_ROUTE = "/api/station/checks/ipv6";
const [IPV4, IPV6_ON] = DISCOVERY.map((o) => o.value);

/** The vnode on step `id` carrying test id `tid`. @param {string} id @param {string} tid */
const vtest = (id, tid) => seen(html`<${StepPage} id=${id} />`).find((v) => v.props?.["data-testid"] === tid);

/** The radio vnode of choice line `v` on step `id`, within the choice row `row` where the step holds several. @param {string} id @param {string} v @param {string} [row] */
const vradio = (id, v, row) => {
  const all = seen(html`<${StepPage} id=${id} />`);
  const list = row ? all.find((x) => isV(x, "div", "chlist") && x.props["data-ask"] === row) : undefined;
  const line = (list ? descend(list) : all).find((x) => isV(x, "div", "chline") && x.props["data-v"] === v);
  return descend(line).find((x) => isV(x, "button", "radio"));
};

/** The lines a step prints for its check, in order. @param {string} id */
const printed = (id) => every(inside(stepOf(id)), "p", "stline").map((p) => said(p));

/** Let the loop turn until `n` checks have been called. @param {number} n */
async function reached(n) {
  for (let turn = 0; checks.length < n; turn += 1) {
    if (turn > 200) throw new Error(`${n} check call(s) never reached the wire; ${checks.length} did`);
    await new Promise((resolve) => setImmediate(resolve));
  }
}

/**
 * Tap `v` with the check's route held, read what the step prints while the check runs, then answer it.
 *
 * @param {() => VNode | undefined} v  the tap
 * @param {string} route
 * @param {unknown} answer
 */
async function tapHeld(v, route, answer) {
  const held = heldReply();
  answered[route] = held.reply;
  const done = fireNow(v(), "onClick", {});
  await reached(1);
  const during = [...printed(page.value)];
  held.answer(ok({ answer, readback: CHECKED }));
  await done;
  await quiesce(w);
  return during;
}

/** Put the copy on the network backend and open the IPv6 step, which applies only there. */
function onNaa() {
  setField("backend", "network");
  page.value = "ipv6";
}

test("the IPv6 step offers the wizard's three answers beside the manual's Discovery paragraph", () => {
  onNaa();
  const step = stepOf("ipv6");
  assert.deepEqual(
    [
      every(inside(step), "div", "chline").map((l) => [attr(l, "data-v"), said(first(l, "span", "chn"))]),
      said(first(step, "div", "man")),
    ],
    [
      [
        ["yes", STATION_COPY.ipv6.answers.yes],
        ["no", STATION_COPY.ipv6.answers.no],
        ["unknown", STATION_COPY.ipv6.answers.unknown],
      ],
      DISCOVERY_MAN,
    ],
  );
});

test("Yes only selects: it shows the explanation with Start and Skip and sends the daemon nothing", async () => {
  onNaa();
  setField("net_device", NAA);
  await tap(vradio("ipv6", "yes"));
  const step = stepOf("ipv6");
  assert.deepEqual(
    [
      every(inside(step), "div", "chline", "cur").map((l) => attr(l, "data-v")),
      every(inside(step), "button")
        .filter((b) => ["ipv6-start", "ipv6-skip"].includes(attr(b, "data-testid") ?? ""))
        .map((b) => said(b)),
      printed("ipv6"),
      [checks, writes, fieldOf("net_ipv6")],
    ],
    [["yes"], [STATION_COPY.ipv6.start, STATION_COPY.ipv6.skip], [], [[], [], ""]],
  );
});

test("Start after Yes runs the IPv6 check on the copy's NAA, printing the wizard's line before the verdict", async () => {
  onNaa();
  setField("net_device", NAA);
  await tap(vradio("ipv6", "yes"));
  const during = await tapHeld(() => vtest("ipv6", "ipv6-start"), IPV6_ROUTE, true);
  assert.deepEqual(
    [checks, during, printed("ipv6"), fieldOf("net_ipv6")],
    [
      [{ at: IPV6_ROUTE, body: { naa: NAA } }],
      [STATION_COPY.ipv6.yesRunning],
      [STATION_COPY.ipv6.yesRunning, STATION_COPY.ipv6.yesGot],
      IPV6_ON,
    ],
  );
});

test("Start after Yes keeps IPv4 and prints the wizard's failure line when the NAA does not stay listed", async () => {
  onNaa();
  setField("net_device", NAA);
  setField("net_ipv6", IPV4);
  await tap(vradio("ipv6", "yes"));
  await tapHeld(() => vtest("ipv6", "ipv6-start"), IPV6_ROUTE, false);
  assert.deepEqual([printed("ipv6").at(-1), fieldOf("net_ipv6")], [STATION_COPY.ipv6.yesFailed, IPV4]);
});

test("I don't know shows the wizard's explanation with Start and Skip, and runs nothing until Start", async () => {
  onNaa();
  await tap(vradio("ipv6", "unknown"));
  const step = stepOf("ipv6");
  const shown = said(first(step, "div", "stdetect")) ?? "";
  assert.deepEqual(
    [
      shown.includes(STATION_COPY.ipv6.detect),
      shown.includes(STATION_COPY.ipv6.skipHint),
      every(inside(step), "button")
        .filter((b) => ["ipv6-start", "ipv6-skip"].includes(attr(b, "data-testid") ?? ""))
        .map((b) => said(b)),
      checks,
    ],
    [true, true, [STATION_COPY.ipv6.start, STATION_COPY.ipv6.skip], []],
  );
});

test("Start prints the wizard's running lines, then its verdict and no cost line, and a kept verdict writes IPv6 on", async () => {
  onNaa();
  setField("net_device", NAA);
  await tap(vradio("ipv6", "unknown"));
  const during = await tapHeld(() => vtest("ipv6", "ipv6-start"), IPV6_ROUTE, true);
  assert.deepEqual(
    [during, printed("ipv6"), every(inside(stepOf("ipv6")), "p", "stcost").length, fieldOf("net_ipv6")],
    [STATION_COPY.ipv6.running, [...STATION_COPY.ipv6.running, STATION_COPY.ipv6.confirmed], 0, IPV6_ON],
  );
});

test("Start with the NAA not staying listed prints the wizard's failure line and leaves IPv4", async () => {
  onNaa();
  setField("net_device", NAA);
  await tap(vradio("ipv6", "unknown"));
  await tapHeld(() => vtest("ipv6", "ipv6-start"), IPV6_ROUTE, false);
  assert.deepEqual([printed("ipv6").at(-1), fieldOf("net_ipv6")], [STATION_COPY.ipv6.failed, IPV4]);
});

test("No and Skip keep IPv4 without calling the check", async () => {
  onNaa();
  setField("net_ipv6", IPV6_ON);
  await tap(vradio("ipv6", "no"));
  const afterNo = fieldOf("net_ipv6");
  setField("net_ipv6", IPV6_ON);
  await tap(vradio("ipv6", "unknown"));
  await tap(vtest("ipv6", "ipv6-skip"));
  assert.deepEqual([afterNo, fieldOf("net_ipv6"), checks], [IPV4, IPV4, []]);
});

const USB_ROUTE = "/api/station/checks/usb-listings";
const FIRST = "hw:CARD=Dac,DEV=0";
const SECOND = "hw:CARD=Dac,DEV=1";

/** Put the copy on ALSA with both listings of one device included and open the USB listings step. */
function withTwoListings() {
  setField("backend", "alsa");
  include(FIRST, true);
  include(SECOND, true);
  page.value = "usb";
}

test("the USB listings step shows the wizard's instruction and its button once two listings are included", () => {
  withTwoListings();
  const step = stepOf("usb");
  assert.deepEqual(
    [said(first(step, "p", "stinstr")), said(inside(step).find((e) => attr(e, "data-testid") === "usb-run"))],
    [STATION_COPY.usb.instruction, STATION_COPY.usb.button],
  );
});

test("a tap runs the USB listings check on the two listings and prints its lines before the verdict", async () => {
  withTwoListings();
  const during = await tapHeld(() => vtest("usb", "usb-run"), USB_ROUTE, { device: FIRST });
  assert.deepEqual(
    [checks, during, printed("usb"), every(inside(stepOf("usb")), "p", "stcost").length],
    [
      [{ at: USB_ROUTE, body: { backend: "alsa", first: FIRST, second: SECOND } }],
      [STATION_COPY.usb.running],
      [STATION_COPY.usb.running, STATION_COPY.usb.found],
      0,
    ],
  );
});

test("the device verdict writes the listing that went as the copy's device, and the step reads it", async () => {
  withTwoListings();
  await tapHeld(() => vtest("usb", "usb-run"), USB_ROUTE, { device: SECOND });
  assert.deepEqual([fieldOf("alsa_device"), said(first(stepOf("usb"), "p", "stdevice"))], [SECOND, SECOND]);
});

test("each failure verdict prints the line naming which and writes no device", async () => {
  const got = [];
  for (const reason of ["both listings are gone", "neither listing is gone"]) {
    checks = [];
    withTwoListings();
    const before = fieldOf("alsa_device");
    await tapHeld(() => vtest("usb", "usb-run"), USB_ROUTE, { reason });
    got.push([printed("usb").at(-1), fieldOf("alsa_device") === before]);
  }
  assert.deepEqual(got, [
    [STATION_COPY.usb.failed(STATION_COPY.usb.bothGone), true],
    [STATION_COPY.usb.failed(STATION_COPY.usb.neitherGone), true],
  ]);
});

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

test("the Connection step offers the wizard's three answers", () => {
  onConnection();
  assert.deepEqual(
    every(inside(stepOf("connection")), "div", "chline").map((l) => [attr(l, "data-v"), said(first(l, "span", "chn"))]),
    [
      ["usb", STATION_COPY.connection.answers.usb],
      ["coax", STATION_COPY.connection.answers.coax],
      ["toslink", STATION_COPY.connection.answers.toslink],
    ],
  );
});

test("coax and Toslink fix the limits themselves, writing them as the copy's rates and hatching beyond them", async () => {
  onConnection();
  await tap(vradio("connection", "coax"));
  const coax = [limits.value, fieldOf("pcm_rate"), fieldOf("sdm_rate")];
  await tap(vradio("connection", "toslink"));
  assert.deepEqual(
    [coax, [limits.value, fieldOf("pcm_rate")], checks],
    [
      [{ pcm: 4 * 48000, sdm: 64 * 48000 }, String(4 * 48000), String(64 * 48000)],
      [{ pcm: 2 * 48000, sdm: 0 }, String(2 * 48000)],
      [],
    ],
  );
});

/** The Connection check's button vnode. */
const vcheck = () => vtest("connection", "connection-run");

test("picking USB or I2S only selects it: no check, no limits, nothing sent, the check's button under it", async () => {
  onConnection();
  await tap(vradio("connection", "usb"));
  const step = stepOf("connection");
  assert.deepEqual(
    [
      every(inside(step), "div", "chline", "cur").map((l) => attr(l, "data-v")),
      every(inside(step), "button")
        .filter((b) => attr(b, "data-testid") === "connection-run")
        .map((b) => said(b)),
      [checks, writes, limits.value, fieldOf("pcm_rate")],
    ],
    [["usb"], [STATION_COPY.connection.check], [[], [], {}, ""]],
  );
});

test("the Connection check's button is drawn only with the USB or I2S answer", async () => {
  onConnection();
  const unanswered = vcheck();
  await tap(vradio("connection", "coax"));
  const coax = vcheck();
  assert.deepEqual([unanswered, coax], [undefined, undefined]);
});

test("the Connection check runs on its button for the copy's device and its answer sets the limits", async () => {
  onConnection();
  await tap(vradio("connection", "usb"));
  const during = await tapHeld(vcheck, CONNECTION_ROUTE, ANNOUNCED);
  assert.deepEqual(
    [checks, during, printed("connection"), limits.value, fieldOf("pcm_rate"), fieldOf("sdm_rate")],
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
  await tap(vradio("connection", "toslink"));
  await tap(vradio("connection", "usb"));
  await tapHeld(vcheck, CONNECTION_ROUTE, null);
  assert.deepEqual([limits.value, fieldOf("pcm_rate")], [{}, String(2 * 48000)]);
});

/** The network station's device and the announcement the app holds for it. */
const NAA_DEVICE = "naa.local/Dac";
const NAA_ANNOUNCED = { device: NAA_DEVICE, pcm_rates: [44100, 48000, 352800], dsd_rates: [6144000] };

/** Hold `caps` as the announcement the app holds, and put the copy on the network backend with its device. @param {Record<string, unknown>} caps */
async function holding(caps) {
  await seedReadings({
    active_preset: { value: LOADED, readonly: true },
    profiles: { value: { options: [{ value: "" }, { value: LOADED }] }, readonly: true },
    device_caps: { value: caps, readonly: true },
  });
  setField("backend", "network");
  setField("net_device", NAA_DEVICE);
  page.value = "connection";
}

test("picking USB or I2S with the held announcement naming the station's device sets its limits and sends nothing", async () => {
  await holding(NAA_ANNOUNCED);
  await tap(vradio("connection", "usb"));
  assert.deepEqual(
    [checks, writes, limits.value, fieldOf("pcm_rate"), fieldOf("sdm_rate")],
    [[], [], { pcm: 8 * 48000, sdm: 128 * 48000 }, String(8 * 48000), String(128 * 48000)],
  );
});

test("picking USB or I2S with another device's announcement fixes no limits", async () => {
  await holding({ ...NAA_ANNOUNCED, device: "naa.local/Other" });
  await tap(vradio("connection", "usb"));
  assert.deepEqual([checks, writes, limits.value], [[], [], {}]);
});

test("Next from Connection lands on USB listings for USB or I2S and past it on Rates for coax, two listings included", async () => {
  onConnection();
  include(FIRST, true);
  include(SECOND, true);
  await tap(vradio("connection", "usb"));
  await tap(vnav("connection").next);
  const usb = page.value;
  page.value = "connection";
  await tap(vradio("connection", "coax"));
  await tap(vnav("connection").next);
  assert.deepEqual([usb, page.value], ["usb", "rates"]);
});

/** What each volume answer writes into the copy, as the daemon's file holds it. */
const VOLUME_YES = {
  fixed_volume_enabled: "0",
  volume_fixed: "0",
  volume_min: "-60",
  volume_max: "-3",
  defaults_volume: "-40",
};

/** The copy's volume answers. */
const volumeNow = () => Object.fromEntries(Object.keys(VOLUME_YES).map((k) => [k, fieldOf(k)]));

/** The lit and unlit lines of the choice row `id` on the volume step. @param {string} id */
const asking = (id) =>
  every(
    inside(every(inside(stepOf("volume")), "div", "chlist").find((e) => attr(e, "data-ask") === id)),
    "div",
    "chline",
  );

test("the Volume step offers the wizard's question with its warning, and holds the clipped question back", () => {
  page.value = "volume";
  const step = stepOf("volume");
  assert.deepEqual(
    [
      asking("volume").map((l) => [attr(l, "data-v"), said(first(l, "span", "chn"))]),
      (said(first(step, "div", "man")) ?? "").includes(STATION_COPY.volume.warning),
      asking("clipped"),
    ],
    [
      [
        ["yes", STATION_COPY.volume.answers.yes],
        ["no", STATION_COPY.volume.answers.no],
      ],
      true,
      [],
    ],
  );
});

test("Yes writes fixed volume off, range -60 to -3 dB and startup -40 dB into the copy", async () => {
  page.value = "volume";
  await tap(vradio("volume", "yes", "volume"));
  assert.deepEqual([volumeNow(), w.stages], [VOLUME_YES, []]);
});

test("No sets fixed volume Auto at -3 dB headroom, shows the clipped question and Hint 1 in place", async () => {
  page.value = "volume";
  await tap(vradio("volume", "no", "volume"));
  const step = said(first(stepOf("volume"), "div", "pbsrows")) ?? "";
  assert.deepEqual(
    [
      [fieldOf("fixed_volume_enabled"), fieldOf("volume_fixed")],
      asking("clipped").map((l) => [attr(l, "data-v"), said(first(l, "span", "chn"))]),
      step.includes(STATION_COPY.volume.clipped),
      step.includes(String(STATION_COPY.volume.hint1[1])),
    ],
    [
      ["0", "1"],
      [
        ["yes", STATION_COPY.volume.clippedAnswers.yes],
        ["no", STATION_COPY.volume.clippedAnswers.no],
      ],
      true,
      true,
    ],
  );
});

test("the clipped-material answer sets Auto headroom at -6 dB for yes and -3 dB for no", async () => {
  page.value = "volume";
  await tap(vradio("volume", "no", "volume"));
  await tap(vradio("volume", "yes", "clipped"));
  const heavy = fieldOf("volume_fixed");
  await tap(vradio("volume", "no", "clipped"));
  assert.deepEqual([heavy, fieldOf("volume_fixed")], ["2", "1"]);
});

test("Hint 2 shows in place with its link, and the rest of it stays in a closed note until `… see more` opens it", async () => {
  openPopover.value = null;
  page.value = "volume";
  await tap(vradio("volume", "no", "volume"));
  const panel = () =>
    /** @type {never} */ (
      every(inside(stepOf("volume")), "div", "pop").find((e) => attr(e, "data-pop") === "station-hint2")
    );
  const shown = (/** @type {string} */ part) => (said(first(stepOf("volume"), "div", "pbsrows")) ?? "").includes(part);
  const closed = [hasAttr(panel(), "hidden"), said(panel())?.includes(String(STATION_COPY.volume.hint2More[0][0]))];
  const link = seen(html`<${StepPage} id="volume" />`).find((v) => isV(v, "button", "seemore"));
  await tap(link);
  assert.deepEqual(
    [shown(String(STATION_COPY.volume.hint2[1])), closed, hasAttr(panel(), "hidden")],
    [true, [true, true], false],
  );
});

// --- a check answer that lands late ------------------------------------------------------------------------------

/**
 * Tap `v` with the check's route held, run `meanwhile`, then answer the held check and let it land.
 *
 * @param {() => VNode | undefined} v  the tap that starts the check
 * @param {string} route
 * @param {unknown} answer
 * @param {() => Promise<void> | void} meanwhile  what the user does while the check is out
 */
async function answerLate(v, route, answer, meanwhile) {
  const held = heldReply();
  answered[route] = held.reply;
  const started = fireNow(v(), "onClick", {});
  await reached(1);
  await meanwhile();
  held.answer(ok({ answer, readback: CHECKED }));
  await started;
  await quiesce(w);
}

test("a Connection answer that lands after another answer was picked writes nothing", async () => {
  onConnection();
  await tap(vradio("connection", "usb"));
  await answerLate(vcheck, CONNECTION_ROUTE, ANNOUNCED, () => fireNow(vradio("connection", "coax"), "onClick", {}));
  assert.deepEqual([limits.value, fieldOf("pcm_rate")], [{ pcm: 4 * 48000, sdm: 64 * 48000 }, String(4 * 48000)]);
});

test("an IPv6 answer that lands after No was picked leaves IPv4", async () => {
  onNaa();
  setField("net_device", NAA);
  await tap(vradio("ipv6", "yes"));
  await answerLate(
    () => vtest("ipv6", "ipv6-start"),
    IPV6_ROUTE,
    true,
    () => fireNow(vradio("ipv6", "no"), "onClick", {}),
  );
  assert.equal(fieldOf("net_ipv6"), IPV4);
});

test("a Connection answer that lands after Discard writes nothing into the reset copy", async () => {
  onConnection();
  await tap(vradio("connection", "usb"));
  await answerLate(vcheck, CONNECTION_ROUTE, ANNOUNCED, () => discardCopy());
  assert.deepEqual([limits.value, fieldOf("pcm_rate")], [{}, ""]);
});

test("a Connection answer that lands after another station was picked writes nothing into its copy", async () => {
  onConnection();
  await tap(vradio("connection", "usb"));
  await answerLate(vcheck, CONNECTION_ROUTE, ANNOUNCED, () => pick(LOADED));
  assert.deepEqual([limits.value, fieldOf("pcm_rate")], [{}, ""]);
});
