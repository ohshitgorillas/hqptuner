// Rendered suite for hqptuner/static/components/faceplate/builders/StationBuilder.js and StationSteps.js: the Station
// builder's rail and its step pages. The rail lists Overview then the ten steps, each with its title and its reading,
// a skipped step in the skip style reading Skipped; a tap opens any entry's page in any order. A step page shows its
// title row with its count and close, the wizard's question as its guide line (or the skip reason), then Back and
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
import {
  bringUp,
  fieldOf,
  page,
  pick,
  setField,
  typed,
} from "../../../../hqptuner/static/store/faceplate/builders/station.js";
import { metadata } from "../../../../hqptuner/static/store/signals.js";
import { body } from "../../../../hqptuner/static/store/faceplate/view.js";
import { elements, attr, text, classes } from "../../support/markup.js";
import { renderTree } from "../../support/vnodeseam.js";
import { every, inside, first, isV, descend, fire as fireNow } from "../../support/rendered/treewalk.js";
import { fieldReading, seedReadings } from "../../support/readings.js";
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

/** @type {StagingWire} */
let w;

beforeEach(async () => {
  w = stagingWire({
    routes: (path) => {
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
  metadata.value = { settings: { output: { backend: { label: "Backend", tooltip: BACKEND_MAN } } } };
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

test("a skipped step's guide line is its skip reason", () => {
  const guide = first(stepOf("ipv6"), "p", "pbguide");
  assert.deepEqual(
    [said(guide), classes(/** @type {never} */ (guide)).includes("skip")],
    [STATION_COPY.steps.ipv6.skip, true],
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
