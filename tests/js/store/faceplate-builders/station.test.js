// Behavioral suite for hqptuner/static/store/faceplate/builders/station.js: the Station builder's store. Opening on the
// loaded station, the picker's entries, switching filling the builder's own copy from the station's saved read and New
// from the running read, Delete offered only for a saved station that is not the loaded one, a confirmed Delete calling
// the route and landing on the loaded station, and a failed Delete keeping the pick.
//
// The wire is the seam: the stations and the loaded one are served as /api/config readings, each station's saved
// settings as /api/preset/{name} (the empty name the running config), and the delete as DELETE /api/preset/{name}.
// Every request is recorded on `w.posts` in arrival order, so "nothing staged" is the absence of a stage request.
//
// Run: node --import ./tests/js/support/vendor-resolve.js --test tests/js/store/faceplate-builders/station.test.js

import { test, beforeEach, afterEach } from "node:test";
import assert from "node:assert/strict";

import { NEW } from "../../../../hqptuner/static/model/builders/builder.js";
import { answerAsk } from "../../../../hqptuner/static/store/faceplate/builders/shell.js";
import { stations } from "../../../../hqptuner/static/store/faceplate/builders/snapshot.js";
import {
  picked,
  copy,
  stationError,
  choices,
  deletable,
  openStationBuilder,
  pick,
  askDelete,
} from "../../../../hqptuner/static/store/faceplate/builders/station.js";
import { seedReadings } from "../../support/readings.js";
import { stagingWire, ok, bad, quiesce } from "../../support/wire/wire.js";

/** @typedef {import("../../support/wire/wire.js").StagingWire} StagingWire */
/** @typedef {import("../../support/wire/wire.js").FakeRequest} FakeRequest */
/** @typedef {{ at: string, body: unknown }} Sent  one request the store sent: "METHOD path" and its parsed body */

/** @type {{ fetch?: unknown }} */
const env = globalThis;
const REAL_FETCH = env.fetch;

const LOADED = "Day";
const OTHER = "Night";
const SPARE = "Spare";

/** Each station's saved settings, by name; the empty name is the running config. @type {Record<string, Record<string, string>>} */
const SAVED = {
  [LOADED]: { volume_level: "-20" },
  [OTHER]: { volume_level: "-30" },
  [SPARE]: { volume_level: "-40" },
  "": { volume_level: "-10" },
};

/** The stations the daemon serves now. @type {string[]} */
let served = [];
/** What the daemon answers a delete with: nothing to refuse, else the refusal. @type {ReturnType<typeof bad> | null} */
let refusal = null;

/** The /api/config fields the wire serves now: the stations and the loaded one. */
const fieldsNow = () => ({
  active_preset: { value: LOADED, readonly: true },
  profiles: { value: { options: [{ value: "" }, ...served.map((value) => ({ value }))] }, readonly: true },
});

/**
 * @param {string} path
 * @param {FakeRequest} opts
 */
const routes = (path, opts) => {
  const method = opts.method ?? "GET";
  if (path === "/api/config" && method === "GET") return ok({ generation: 0, fields: fieldsNow() });
  if (path === "/api/livepresets") return ok({ presets: [], stations: {}, station: LOADED });
  if (path === "/api/matrixmodes") return ok({ presets: {} });
  if (path.startsWith("/api/preset/")) {
    const name = decodeURIComponent(path.slice("/api/preset/".length));
    if (method === "DELETE") {
      if (refusal) return refusal;
      served = served.filter((s) => s !== name);
      return ok({ deleted: name });
    }
    return ok({ name, config: SAVED[name] });
  }
  return undefined;
};

/** @type {StagingWire} */
let w;

beforeEach(async () => {
  served = [LOADED, OTHER, SPARE];
  refusal = null;
  w = stagingWire({ routes });
  const inner = /** @type {(path: string, opts?: FakeRequest) => Promise<unknown>} */ (env.fetch);
  env.fetch = (/** @type {string} */ path, /** @type {FakeRequest} */ opts = {}) => {
    w.posts.push({ at: `${opts.method ?? "GET"} ${path}`, body: opts.body ? JSON.parse(opts.body) : null });
    return inner(path, opts);
  };
  await seedReadings(fieldsNow(), 0);
  await openStationBuilder();
  await quiesce(w);
  w.posts.length = 0;
});

afterEach(() => {
  env.fetch = REAL_FETCH;
});

/** The requests sent so far, as "METHOD path". */
const sent = () => /** @type {Sent[]} */ (w.posts).map((p) => p.at);

test("the builder opens on the loaded station with its saved settings as its copy", () => {
  assert.deepEqual([picked.value, copy.value], [LOADED, SAVED[LOADED]]);
});

test("the picker lists every saved station in the served order, then New station", () => {
  assert.deepEqual(choices(), [LOADED, OTHER, SPARE, NEW]);
});

test("picking another station fills the copy from its saved read", async () => {
  await pick(OTHER);
  await quiesce(w);
  assert.deepEqual([picked.value, copy.value], [OTHER, SAVED[OTHER]]);
});

test("picking another station stages nothing", async () => {
  await pick(OTHER);
  await quiesce(w);
  assert.deepEqual(
    sent().filter((at) => at.includes("/api/config/")),
    [],
  );
});

test("picking New station fills the copy from the running config", async () => {
  await pick(NEW);
  await quiesce(w);
  assert.deepEqual([picked.value, copy.value, sent()], [NEW, SAVED[""], ["GET /api/preset/"]]);
});

test("Delete is offered for a saved station other than the loaded one, never for the loaded one or New", async () => {
  const offered = [];
  for (const name of [LOADED, OTHER, NEW]) {
    await pick(name);
    offered.push(deletable());
  }
  assert.deepEqual(offered, [false, true, false]);
});

test("a confirmed Delete removes the station, re-reads the list and lands on the loaded station", async () => {
  await pick(OTHER);
  askDelete();
  answerAsk();
  await quiesce(w);
  assert.deepEqual(
    [sent().includes(`DELETE /api/preset/${OTHER}`), stations(), picked.value, copy.value],
    [true, [LOADED, SPARE], LOADED, SAVED[LOADED]],
  );
});

test("a failed Delete leaves the station picked and says why", async () => {
  refusal = bad(502, "The daemon did not answer.");
  await pick(OTHER);
  askDelete();
  answerAsk();
  await quiesce(w);
  assert.deepEqual(
    [picked.value, stations(), stationError.value],
    [OTHER, [LOADED, OTHER, SPARE], "The daemon did not answer."],
  );
});
