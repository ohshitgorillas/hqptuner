// Rendered suite for hqptuner/static/components/faceplate/builders/StationBuilder.js and StationOverview.js: the Station
// builder's body. The body named for the station, its rail's Overview entry reading the shown station's name, and the
// overview page: the title row and its close, the Station picker with every saved station then New station, the Name
// window, the confirm line, and Delete only where the store says it is deletable.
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
  StationRail,
} from "../../../../hqptuner/static/components/faceplate/builders/StationBuilder.js";
import { StationOverview } from "../../../../hqptuner/static/components/faceplate/builders/StationOverview.js";
import { NEW, OVERVIEW } from "../../../../hqptuner/static/model/builders/builder.js";
import { ask } from "../../../../hqptuner/static/store/faceplate/builders/shell.js";
import { STATION_COPY } from "../../../../hqptuner/static/store/faceplate/builders/station-data.js";
import { picked, pick } from "../../../../hqptuner/static/store/faceplate/builders/station.js";
import { body } from "../../../../hqptuner/static/store/faceplate/view.js";
import { elements, attr, text } from "../../support/markup.js";
import { renderTree } from "../../support/vnodeseam.js";
import { every, inside, first, isV, descend, fire as fireNow } from "../../support/rendered/treewalk.js";
import { seedReadings } from "../../support/readings.js";
import { stagingWire, ok, quiesce } from "../../support/wire/wire.js";

/** @typedef {import("../../support/wheel.js").VNode} VNode */
/** @typedef {import("../../support/wire/wire.js").StagingWire} StagingWire */

/** @type {{ fetch?: unknown }} */
const env = globalThis;
const REAL_FETCH = env.fetch;

const LOADED = "Day";
const OTHER = "Night";
const STATIONS = [LOADED, OTHER, "Spare"];

/** @type {StagingWire} */
let w;

beforeEach(async () => {
  w = stagingWire({
    routes: (path) => (path.startsWith("/api/preset/") ? ok({ name: path, config: {} }) : undefined),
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

/** The foot's Delete button vnode, if drawn. */
const vdelete = () => descend(seen().find((v) => isV(v, "div", "pbfoot"))).find((v) => v.type === "button");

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
  assert.deepEqual([loaded, labels()], [[], [STATION_COPY.remove]]);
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
