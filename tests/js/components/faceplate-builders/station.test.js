// Rendered suite for hqptuner/static/components/faceplate/builders/StationBuilder.js and StationOverview.js: the Station
// builder's body. The body named for the station, its rail's Overview entry reading the shown station's name, and the
// overview page: the title row and its close, the Station picker with every saved station then New station, the Name
// window, the confirm line, and Delete only where the store says it is deletable. The foot: the state line with the
// restart mark while saving restarts the engine, Discard and Save after Delete switched as the store says, the overwrite
// question and a save on Confirm, and the refusal under the state line for a Save with no name.
//
// Driven at the wire, as tests/js/store/faceplate-builders/station.test.js is: the stations and the loaded one as
// readings, each station's saved settings on /api/preset/{name}. The station picked is the store's `picked`, the confirm
// line's question the shell's `ask`, the body the view's `body`. Taps are fired through the renderer's vnode seam, since
// render-to-string fires no events. Every sentence asserted is read from the copy module, never retyped.
//
// Run: node --import ./tests/js/support/vendor-resolve.js --test tests/js/components/faceplate-builders/station.test.js

import { test, beforeEach, afterEach } from "node:test";
import assert from "node:assert/strict";
import { render } from "preact-render-to-string";

import { html } from "../../../../hqptuner/static/lib/dom.js";
import {
  StationBuilder,
  StationPage,
  StationRail,
} from "../../../../hqptuner/static/components/faceplate/builders/StationBuilder.js";
import { StationOverview } from "../../../../hqptuner/static/components/faceplate/builders/StationOverview.js";
import { NEW, OVERVIEW } from "../../../../hqptuner/static/model/builders/builder.js";
import { DISAMBIGUATION, STEP_IDS } from "../../../../hqptuner/static/model/builders/station.js";
import { StepPage } from "../../../../hqptuner/static/components/faceplate/builders/StationSteps.js";
import { include } from "../../../../hqptuner/static/store/faceplate/builders/station-checks.js";
import { ask } from "../../../../hqptuner/static/store/faceplate/builders/shell.js";
import { STATION_COPY } from "../../../../hqptuner/static/store/faceplate/builders/station-data.js";
import {
  ask as askStep,
  picked,
  pick,
  page,
  setField,
  typed,
  stateNow,
} from "../../../../hqptuner/static/store/faceplate/builders/station.js";
import { engineStatus } from "../../../../hqptuner/static/store/signals.js";
import { body } from "../../../../hqptuner/static/store/faceplate/view.js";
import { elements, attr, text, hasAttr, classes } from "../../support/markup.js";
import { renderTree } from "../../support/vnodeseam.js";
import { every, inside, first, kids, isV, descend, fire as fireNow } from "../../support/rendered/treewalk.js";
import { fieldReading, seedReadings } from "../../support/readings.js";
import { stagingWire, ok, quiesce } from "../../support/wire/wire.js";

/** @typedef {import("../../support/wheel.js").VNode} VNode */
/** @typedef {import("../../support/wire/wire.js").StagingWire} StagingWire */

/** @type {{ fetch?: unknown }} */
const env = globalThis;
const REAL_FETCH = env.fetch;

const LOADED = "Day";
const OTHER = "Night";
const STATIONS = [LOADED, OTHER, "Spare"];

/** A network station's device, and two listings of one ALSA device. */
const NAA = "naa: Dac";
const LISTINGS = ["hw:CARD=Dac,DEV=0", "hw:CARD=Dac,DEV=1"];

/** The USB listings check's route. */
const USB_ROUTE = "/api/station/checks/usb-listings";

/** @type {StagingWire} */
let w;
/** The stations the wire was asked to save, in arrival order. @type {string[]} */
let puts = [];

beforeEach(async () => {
  puts = [];
  w = stagingWire({
    routes: (path, opts) => {
      if (path === "/api/engine") return ok({ engine: {}, active_config: LOADED });
      if (path === USB_ROUTE) return ok({ answer: { device: LISTINGS[1] }, restored: null });
      if (!path.startsWith("/api/preset/")) return undefined;
      const name = decodeURIComponent(path.slice("/api/preset/".length));
      if (opts.method !== "PUT") return ok({ name: path, config: {} });
      puts.push(name);
      return ok({ name, restarted: false });
    },
  });
  await seedReadings({
    active_preset: { value: LOADED, readonly: true },
    profiles: { value: { options: [{ value: "" }, ...STATIONS.map((value) => ({ value }))] }, readonly: true },
  });
  ask.value = null;
  body.value = "station";
  await pick(LOADED);
  await quiesce(w);
});

afterEach(() => {
  env.fetch = REAL_FETCH;
  engineStatus.value = null;
});

/** Pick `name` and let the wire settle. @param {string} name */
async function onStation(name) {
  await pick(name);
  await quiesce(w);
}

const builderTree = () => html`<${StationBuilder} />`;
const railTree = () => html`<${StationRail} />`;
const overviewTree = () => html`<${StationOverview} />`;

/** @type {Record<string, string>} */
const ENTITY = { quot: '"', "#39": "'", lt: "<", gt: ">", amp: "&" };

/** What a reader sees inside an element, the renderer's entities decoded. @param {import("../../support/markup.js").MarkupElement | undefined} e */
const said = (e) => (e ? text(e).replace(/&(quot|#39|lt|gt|amp);/g, (_, k) => ENTITY[k]) : null);

/** Every element of one render of the overview. */
const drawn = () => elements(render(overviewTree()));

/** The first `name.cls…` of one render of the overview. @param {string} name @param {...string} cls */
const one = (name, ...cls) => every(drawn(), name, ...cls)[0];

/** The rail's entries, in document order. */
const entries = () => every(elements(render(railTree())), "button", "st");

/** The picker's select. */
const picker = () => first(one("label", "vfd", "pbpick"), "select");

/** The foot's buttons, in document order. */
const footButtons = () => every(inside(one("div", "pbfoot")), "button");

/**
 * Every vnode one render of the overview builds.
 *
 * @returns {VNode[]}
 */
const seen = () => /** @type {VNode[]} */ (renderTree(overviewTree()).seen);

/** The foot's button vnodes, in document order. */
const vfoot = () => descend(seen().find((v) => isV(v, "div", "pbfoot"))).filter((v) => v.type === "button");

/** The foot's Delete button vnode, if drawn. */
const vdelete = () => vfoot()[2];

/** Tap a vnode and let the wire settle. @param {VNode | undefined} v */
async function tap(v) {
  await fireNow(v, "onClick", {});
  await quiesce(w);
}

test("the body named for the station is the Station builder's, with its rail and page", () => {
  const out = elements(render(builderTree()));
  const shown = every(out, "div", "body")[0];
  assert.deepEqual(
    [attr(shown, "data-body"), every(out, "nav", "rail").length, every(out, "main", "page").length],
    ["station", 1, 1],
  );
});

test("the rail's first entry is Overview, reading the loaded station's name", () => {
  const [entry] = entries();
  assert.deepEqual(
    [attr(entry, "data-stage"), said(first(entry, "span", "n")), said(first(entry, "span", "v"))],
    [OVERVIEW, STATION_COPY.overview, LOADED],
  );
});

test("the rail reads New station for New", async () => {
  await onStation(NEW);
  assert.equal(said(first(entries()[0], "span", "v")), STATION_COPY.newLabel);
});

test("the title row names the builder and its close returns to the chain", async () => {
  const row = one("div", "btitle");
  const close = descend(seen().find((v) => isV(v, "div", "btitle"))).find((v) => v.type === "button");
  await tap(close);
  assert.deepEqual([said(first(row, "span", "t")), body.value], [STATION_COPY.title, "chain"]);
});

test("the picker lists every saved station, then New station, on the station picked", () => {
  const options = every(inside(picker()), "option").map((o) => [attr(o, "value"), said(o)]);
  assert.deepEqual(options, [...STATIONS.map((n) => [n, n]), [NEW, STATION_COPY.newLabel]]);
});

test("the Name window shows the shown station's name", async () => {
  const name = () => attr(first(one("label", "bname"), "input"), "value");
  const before = name();
  await onStation(OTHER);
  assert.deepEqual([before, name()], [LOADED, OTHER]);
});

test("Delete is not drawn for the loaded station and is drawn for another", async () => {
  const labels = () => footButtons().map(said);
  const loaded = labels();
  await onStation(OTHER);
  assert.deepEqual(
    [loaded, labels()],
    [
      [STATION_COPY.scratch, STATION_COPY.change, STATION_COPY.discard, STATION_COPY.save],
      [STATION_COPY.scratch, STATION_COPY.change, STATION_COPY.remove, STATION_COPY.discard, STATION_COPY.save],
    ],
  );
});

test("tapping Delete puts the question for the picked station on the confirm line", async () => {
  await onStation(OTHER);
  await tap(vdelete());
  const line = one("div", "bask");
  assert.deepEqual(
    [picked.value, said(first(line, "span")), every(inside(line), "button").map(said)],
    [OTHER, STATION_COPY.deleteQuestion(OTHER), [STATION_COPY.confirm, STATION_COPY.cancel]],
  );
});

/** The Name window's input vnode. */
const vname = () => descend(seen().find((v) => isV(v, "label", "vfd", "bname"))).find((v) => isV(v, "input", "bnin"));

/** Type `value` into the Name window. @param {string} value */
async function typeName(value) {
  const target = { value };
  await fireNow(vname(), "onInput", { target, currentTarget: target });
}

/** The foot's Discard and Save vnodes. */
const vswitches = () =>
  descend(seen().find((v) => isV(v, "div", "pbfoot")))
    .filter((v) => v.type === "button")
    .slice(-2);

/** The foot's restart marks. */
const marks = () => every(inside(one("div", "pbfoot")), "span", "rs");

/** Whether the foot's Discard and Save are disabled, in that order. */
const switchedOff = () =>
  footButtons()
    .slice(-2)
    .map((b) => hasAttr(b, "disabled"));

test("typing in the Name window reaches the builder's copy", async () => {
  await typeName("Evening");
  assert.equal(typed.value, "Evening");
});

test("the foot's state line follows the store's state", async () => {
  const line = () => said(first(one("div", "pbfoot"), "div", "pbstate"));
  await onStation(OTHER);
  const clean = line();
  await typeName("Evening");
  assert.deepEqual([clean, line()], [STATION_COPY.state.saved, STATION_COPY.state[stateNow().line]]);
});

test("the restart mark is drawn for the loaded station once changed and not for another", async () => {
  await typeName("Evening");
  const loaded = marks().length;
  await onStation(OTHER);
  await typeName("Evening");
  assert.deepEqual([loaded, marks().length], [1, 0]);
});

test("Discard and Save are switched off while clean and on once the copy differs", async () => {
  const clean = switchedOff();
  await typeName("Evening");
  assert.deepEqual(
    [clean, switchedOff()],
    [
      [true, true],
      [false, false],
    ],
  );
});

test("Discard puts the Name back and switches itself off", async () => {
  await typeName("Evening");
  await tap(vswitches()[0]);
  assert.deepEqual([typed.value, switchedOff()], [LOADED, [true, true]]);
});

test("Save over the name of another station asks first, and Confirm then saves", async () => {
  await onStation(OTHER);
  await typeName("Spare");
  await tap(vswitches()[1]);
  const line = one("div", "bask");
  const asked = said(first(line, "span"));
  const before = puts.length;
  await tap(descend(seen().find((v) => isV(v, "div", "bask"))).find((v) => v.type === "button"));
  assert.deepEqual([asked, before, puts], [STATION_COPY.overwrite("Spare"), 0, ["Spare"]]);
});

test("Save with no name says so under the state line and saves nothing", async () => {
  await onStation(NEW);
  await tap(vswitches()[1]);
  const caption = first(one("div", "pbfoot"), "div", "pbcap");
  assert.deepEqual([said(caption), classes(first(caption, "span"))], [STATION_COPY.noName, ["bref"]]);
});

/** The holds' rows as vnodes, in document order. */
const vholds = () => descend(seen().find((v) => isV(v, "div", "pbholds"))).filter((v) => isV(v, "button", "pbhold"));

test("the chain picture lights Volume and Output as the station's part and no other stage", () => {
  const lit = every(inside(one("ol", "pbchain")), "li", "mx").map((li) => said(every(inside(li), "span").at(-1)));
  const all = every(inside(one("ol", "pbchain")), "li").length;
  assert.deepEqual([lit, all > 2], [["Volume", "Output"], true]);
});

/**
 * A paragraph as a reader sees it: its runs' text joined, the tags gone.
 *
 * @param {string | import("../../../../hqptuner/static/store/faceplate/builders/station-data.js").Para} para
 */
const plain = (para) =>
  typeof para === "string" ? para : para.map((x) => (typeof x === "string" ? x : Object.values(x).at(-1))).join("");

test("the Overview opens with the owner's greeting, its three paragraphs whole and first", () => {
  const paras = every(drawn(), "p").slice(0, 3).map(said);
  assert.deepEqual(paras, STATION_COPY.greeting.map(plain));
});

test("the wizard's paragraphs on defining stations and on Combo are not on the Overview", () => {
  const shown = said(one("div", "stov")) ?? "";
  assert.deepEqual(
    STATION_COPY.intro.map((p) => shown.includes(plain(p))),
    [false, false],
  );
});

/** The walk's nine steps in the owner's order (D-12). */
const NINE = ["name", "backend", "device", "connection", "mode", "rates", "bits", "volume", "hardware"];

test("what the station holds lists the nine steps by title, then Matrix profiles", () => {
  const titles = every(inside(one("div", "pbholds")), "button", "pbhold").map((r) => said(first(r, "b")));
  assert.deepEqual(titles, [...NINE.map((id) => STATION_COPY.steps[id]?.title), STATION_COPY.matrix]);
});

test("what the station holds reads an answered step's value beside its title", () => {
  askStep("connection", "usb");
  const rows = every(inside(one("div", "pbholds")), "button", "pbhold");
  assert.equal(
    said(first(rows[STEP_IDS.indexOf("connection")], "span", "pa")),
    STATION_COPY.connection.answers.usb.label,
  );
});

test("a hold's › opens its step", async () => {
  page.value = OVERVIEW;
  await tap(vholds()[STEP_IDS.indexOf("volume")]);
  assert.equal(page.value, "volume");
});

test("Matrix profiles' › swaps the body to the Profile builder", async () => {
  await tap(vholds().at(-1));
  assert.equal(body.value, "profile");
});

test("the HQPTuner Tips line sits beside Matrix profiles, its bold run kept", () => {
  const pair = every(inside(one("div", "pbholds")), "div").find((d) =>
    kids(d).some((k) => k.name === "button" && said(first(k, "b")) === STATION_COPY.matrix),
  );
  const tip = kids(pair).find((k) => k.name === "p");
  assert.deepEqual(
    [kids(pair).map((k) => k.name), said(tip), said(tip && first(tip, "b"))],
    [["button", "p"], plain(STATION_COPY.nameTips), /** @type {{ b: string }} */ (STATION_COPY.nameTips[0]).b],
  );
});

test("Start from scratch opens New station at the Name step", async () => {
  await onStation(OTHER);
  await tap(vfoot()[0]);
  assert.deepEqual([picked.value, page.value], [NEW, STEP_IDS[0]]);
});

test("Change something opens the shown station at the Name step", async () => {
  await onStation(OTHER);
  page.value = OVERVIEW;
  await tap(vfoot()[1]);
  assert.deepEqual([picked.value, page.value], [OTHER, STEP_IDS[0]]);
});

/** The up-front restart line as the page at `at` draws it. @param {string} at */
const noticeAt = (at) => {
  page.value = at;
  return every(elements(render(html`<${StationPage} />`)), "p", "pbcap")
    .filter((p) => attr(p, "data-testid") === "restart-notice")
    .map((p) => text(p));
};

/** The engine reports playing. */
const playing = () => {
  engineStatus.value = { status: { state: 2 } };
};

test("a new station started while playing says the engine will restart, on the Overview and on the first step", async () => {
  playing();
  await onStation(NEW);
  assert.deepEqual(
    [noticeAt(OVERVIEW), noticeAt(STEP_IDS[0])],
    [[STATION_COPY.restartNotice], [STATION_COPY.restartNotice]],
  );
});

test("a new station started with nothing playing says nothing about a restart", async () => {
  await onStation(NEW);
  assert.deepEqual([noticeAt(OVERVIEW), noticeAt(STEP_IDS[0])], [[], []]);
});

test("changing a saved station while playing says nothing about a restart", () => {
  playing();
  assert.deepEqual([noticeAt(OVERVIEW), noticeAt(STEP_IDS[0])], [[], []]);
});

test("the restart line shows nowhere past the first step, and nothing is switched off by it", async () => {
  playing();
  await onStation(NEW);
  assert.deepEqual(
    [
      noticeAt("device"),
      every(elements(render(html`<${StationPage} />`)), "button").some((b) => hasAttr(b, "disabled")),
    ],
    [[], false],
  );
});

/** The test ids of the buttons that start a check: the only controls on a step that may send the daemon a write. */
const CHECK_BUTTONS = ["refresh-devices", "bring-up-refresh", "usb-run", "ipv6-start", "connection-run"];

/** The handlers a person's tap, tick, typing or key reaches. */
const HANDLERS = ["onClick", "onChange", "onInput", "onKeyDown"];

test("no answer line, segment, tick, number field or key on the nine steps or the disambiguation page sends a write", async () => {
  await seedReadings({
    active_preset: { value: LOADED, readonly: true },
    profiles: { value: { options: [{ value: "" }, ...STATIONS.map((value) => ({ value }))] }, readonly: true },
    backend: fieldReading("alsa", {
      choices: [
        { value: "network", label: "Network Audio" },
        { value: "alsa", label: "ALSA" },
      ],
    }),
    net_device: fieldReading(NAA, { choices: [{ value: NAA, label: "naa.local: Dac" }] }),
  });
  /** Every request that is not a GET, as `METHOD path`. @type {string[]} */
  const writes = [];
  const served = /** @type {(path: string, opts?: { method?: string }) => Promise<unknown>} */ (env.fetch);
  env.fetch = (/** @type {string} */ path, /** @type {{ method?: string }} */ opts) => {
    if ((opts?.method ?? "GET") !== "GET") writes.push(`${opts?.method} ${path}`);
    return served(path, opts);
  };
  const event = { currentTarget: { checked: true, value: "3" }, key: "ArrowRight" };
  for (const id of [...STEP_IDS, DISAMBIGUATION]) {
    setField("backend", "network");
    setField("net_device", NAA);
    for (const listing of LISTINGS) include(listing, true);
    for (let pass = 0; pass < 3; pass += 1) {
      const controls = /** @type {VNode[]} */ (renderTree(html`<${StepPage} id=${id} />`).seen).filter(
        (v) => typeof v.type === "string" && !CHECK_BUTTONS.includes(String(v.props?.["data-testid"])),
      );
      for (const v of controls) for (const handler of HANDLERS) await fireNow(v, handler, event);
      await quiesce(w);
      body.value = "station";
      page.value = id;
    }
  }
  assert.deepEqual([writes, w.stages, puts], [[], [], []]);
});

// --- the disambiguation page ---------------------------------------------------------------------------------------

/** A page's Back and Next vnodes. @param {string} id */
const vnav = (id) => {
  const nav = /** @type {VNode[]} */ (renderTree(html`<${StepPage} id=${id} />`).seen).find((v) =>
    isV(v, "div", "pbnav"),
  );
  const [back, next] = descend(nav).filter((v) => v.type === "button");
  return { back, next };
};

/** Where Next on `id` lands. @param {string} id */
async function nextFrom(id) {
  page.value = id;
  await tap(vnav(id).next);
  return page.value;
}

/** Where Back on `id` lands. @param {string} id */
async function backFrom(id) {
  page.value = id;
  await tap(vnav(id).back);
  return page.value;
}

/** Put the copy on ALSA with the first `n` of the two listings included. @param {number} n */
function including(n) {
  setField("backend", "alsa");
  for (const listing of LISTINGS.slice(0, n)) include(listing, true);
}

/** Run the disambiguation page's check from its button. */
async function disambiguate() {
  page.value = DISAMBIGUATION;
  const run = /** @type {VNode[]} */ (renderTree(html`<${StepPage} id=${DISAMBIGUATION} />`).seen).find(
    (v) => v.props?.["data-testid"] === "usb-run",
  );
  await tap(run);
}

test("Next on Device reaches the disambiguation page with two listings included and Connection with one", async () => {
  including(2);
  const two = await nextFrom("device");
  include(LISTINGS[1], false);
  assert.deepEqual([two, await nextFrom("device")], [DISAMBIGUATION, "connection"]);
});

test("Back from Connection reaches the disambiguation page with two included before its check ran", async () => {
  including(2);
  assert.equal(await backFrom("connection"), DISAMBIGUATION);
});

test("the disambiguation page carries no step number, where a step's page does", () => {
  including(2);
  const counts = (/** @type {string} */ id) =>
    every(elements(render(html`<${StepPage} id=${id} />`)), "span", "pbn")
      .map((e) => said(e))
      .filter(Boolean).length;
  assert.deepEqual([counts(DISAMBIGUATION), counts("device")], [0, 1]);
});

test("once its check has run, Next on Device and Back from Connection pass the disambiguation page by", async () => {
  including(2);
  await disambiguate();
  assert.deepEqual([await nextFrom("device"), await backFrom("connection")], ["connection", "device"]);
});

test("unticking one of two listings takes the disambiguation page out of the way back from Connection", async () => {
  including(2);
  include(LISTINGS[0], false);
  assert.equal(await backFrom("connection"), "device");
});

test("the Device page keeps its own rows while two listings are included", () => {
  including(2);
  const step = every(elements(render(html`<${StepPage} id="device" />`)), "div", "pbstepp")[0];
  assert.deepEqual(
    [attr(step, "data-step"), every(inside(step), "div", "drow").map((r) => attr(r, "data-field"))],
    ["device", ["device"]],
  );
});
