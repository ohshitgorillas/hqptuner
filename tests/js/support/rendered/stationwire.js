// The wire the Station builder's step suites drive their pages from: a staging wire that records every check request
// and every write, answers each check route with what a test set, serves the loaded station's saved settings, and the
// readers and taps those suites share. The steps, Connection and Rates component suites use it; each keeps its own
// readings, metadata and assertions.

import { render } from "preact-render-to-string";

import { html } from "../../../../hqptuner/static/lib/dom.js";
import { StepPage } from "../../../../hqptuner/static/components/faceplate/builders/StationSteps.js";
import { OVERVIEW } from "../../../../hqptuner/static/model/builders/builder.js";
import { clearChecks } from "../../../../hqptuner/static/store/faceplate/builders/station-checks.js";
import { bringUp, page, pick, setField } from "../../../../hqptuner/static/store/faceplate/builders/station.js";
import { body } from "../../../../hqptuner/static/store/faceplate/view.js";
import { elements, text } from "../markup.js";
import { every, inside, fire as fireNow } from "./treewalk.js";
import { heldReply, seedReadings } from "../readings.js";
import { stagingWire, ok, quiesce } from "../wire/wire.js";

/** @typedef {import("../wheel.js").VNode} VNode */
/** @typedef {import("../wire/wire.js").StagingWire} StagingWire */
/** @typedef {import("../wire/wire.js").FakeResponse} FakeResponse */

/** The station the readings name as loaded. */
export const LOADED = "Day";

/** A check's readback when the daemon was put back as it was. */
export const CHECKED = { restored: true, unrestored: [] };

/**
 * What the wire heard and what it answers, reset by each `stationWire`.
 *
 * answered: what each check route answers; a test sets it. checks: the checks' requests in arrival order. saved: the
 * settings the loaded station saved; a test sets them. writes: every request that is not a GET, as `METHOD path`, in
 * arrival order.
 *
 * @type {{
 *   answered: Record<string, FakeResponse | Promise<FakeResponse>>,
 *   checks: { at: string, body: unknown }[],
 *   saved: Record<string, string>,
 *   writes: string[],
 * }}
 */
export const heard = { answered: {}, checks: [], saved: {}, writes: [] };

/** @type {StagingWire | undefined} */
let current;

/** A fresh staging wire for one test, with `heard` emptied and the checks cleared. */
export function stationWire() {
  heard.answered = {};
  heard.checks = [];
  heard.saved = {};
  heard.writes = [];
  clearChecks();
  current = stagingWire({
    routes: (path, opts) => {
      if ((opts.method ?? "GET") !== "GET") heard.writes.push(`${opts.method} ${path}`);
      if (path.startsWith("/api/station/checks/")) {
        heard.checks.push({ at: path, body: opts.body ? JSON.parse(opts.body) : null });
        return heard.answered[path];
      }
      if (path === "/api/engine") return ok({ engine: {}, active_config: LOADED });
      return path.startsWith("/api/preset/") ? ok({ name: path, config: heard.saved }) : undefined;
    },
  });
  return current;
}

/** The wire the running test opened. */
function wire() {
  if (!current) throw new Error("stationWire() was not called");
  return current;
}

/**
 * Seed the readings a station suite starts from: the stations, the loaded one, and `extra` beside them.
 *
 * @param {Record<string, unknown>} [extra]
 */
export const stationReadings = (extra = {}) =>
  seedReadings({
    active_preset: { value: LOADED, readonly: true },
    profiles: { value: { options: [{ value: "" }, { value: LOADED }] }, readonly: true },
    ...extra,
  });

/** Open the loaded station in the builder on its Overview, its copy on ALSA. */
export async function openStation() {
  bringUp.value = false;
  body.value = "station";
  await pick(LOADED);
  await quiesce(wire());
  page.value = OVERVIEW;
  setField("backend", "alsa");
}

/** @type {Record<string, string>} */
const ENTITY = { quot: '"', "#39": "'", lt: "<", gt: ">", amp: "&" };

/** What a reader sees inside an element, the renderer's entities decoded. @param {import("../markup.js").MarkupElement | undefined} e */
export const said = (e) => (e ? text(e).replace(/&(quot|#39|lt|gt|amp);/g, (_, k) => ENTITY[k]) : null);

/** The step page as drawn for `id`. @param {string} id */
export const stepOf = (id) => every(elements(render(html`<${StepPage} id=${id} />`)), "div", "pbstepp")[0];

/** Tap a vnode and let the wire settle. @param {VNode | undefined} v */
export async function tap(v) {
  await fireNow(v, "onClick", {});
  await quiesce(wire());
}

/** The lines a step prints for its check, in order. @param {string} id */
export const printed = (id) => every(inside(stepOf(id)), "p", "stline").map((p) => said(p));

/** Let the loop turn until `n` checks have been called. @param {number} n */
async function reached(n) {
  for (let turn = 0; heard.checks.length < n; turn += 1) {
    if (turn > 200) throw new Error(`${n} check call(s) never reached the wire; ${heard.checks.length} did`);
    await new Promise((resolve) => setImmediate(resolve));
  }
}

/**
 * Tap `v` with the check's route held, read what the step prints while the check runs, run `meanwhile`, then answer
 * the held check and let it land. Returns the lines read while it ran.
 *
 * @param {() => VNode | undefined} v  the tap that starts the check
 * @param {string} route
 * @param {unknown} answer
 * @param {() => Promise<unknown> | unknown} [meanwhile]  what the user does while the check is out
 */
export async function tapHeld(v, route, answer, meanwhile = () => undefined) {
  const held = heldReply();
  heard.answered[route] = held.reply;
  const done = fireNow(v(), "onClick", {});
  await reached(1);
  const during = [...printed(page.value)];
  await meanwhile();
  held.answer(ok({ answer, readback: CHECKED }));
  await done;
  await quiesce(wire());
  return during;
}
