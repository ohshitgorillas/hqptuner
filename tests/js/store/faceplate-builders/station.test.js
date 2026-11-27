// Behavioral suite for hqptuner/static/store/faceplate/builders/station.js: the Station builder's store. Opening on the
// loaded station, the picker's entries, switching filling the builder's own copy from the station's saved read and New
// from the running read, Delete offered only for a saved station that is not the loaded one, a confirmed Delete calling
// the route and landing on the loaded station, and a failed Delete keeping the pick. Saving: the copy holds the Name
// typed and the answers and reads dirty when either differs from what the station was opened with, Discard puts them
// back, the state line says what Save costs, Save sends the start station, the answers and the Hardware overrides, lands
// on the saved name with the copy clean, and a failed Save leaves the copy dirty. The answers never reach the pending
// buffer.
//
// The wire is the seam: the stations and the loaded one are served as /api/config readings, each station's saved
// settings as /api/preset/{name} (the empty name the running config), the running engine's Hardware as /api/engine, and
// the delete and the save as DELETE and PUT /api/preset/{name}.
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
  typed,
  answers,
  hardware,
  dirty,
  stateNow,
  discardCopy,
  save,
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

/** The running engine's Hardware attributes, as GET /api/engine serves them. */
const RUNNING_HARDWARE = {
  cuda: "1",
  multicore: "auto",
  ecores: "default",
  cuda_dev: "-1",
  cuda_cdev: "-1",
  nblocks: "16",
};

/** The stations the daemon serves now. @type {string[]} */
let served = [];
/** What the daemon answers a delete or a save with: nothing to refuse, else the refusal. @type {ReturnType<typeof bad> | null} */
let refusal = null;

/** The /api/config fields the wire serves now: the stations and the loaded one. */
const fieldsNow = () => ({
  active_preset: { value: LOADED, readonly: true },
  profiles: { value: { options: [{ value: "" }, ...served.map((value) => ({ value }))] }, readonly: true },
});

/**
 * The daemon's answer to a save: the station is kept under its name, in place of the one the builder started from.
 *
 * @param {string} name
 * @param {FakeRequest} opts
 */
const savedAs = (name, opts) => {
  if (refusal) return refusal;
  const { source } = JSON.parse(opts.body ?? "{}");
  served = [...served.filter((s) => s !== source && s !== name), name];
  SAVED[name] = SAVED[source] ?? SAVED[""];
  return ok({ name, restarted: source === LOADED });
};

/**
 * The routes under /api/preset/{name}: the saved read, the save and the delete.
 *
 * @param {string} name
 * @param {FakeRequest} opts
 */
const presetRoute = (name, opts) => {
  const method = opts.method ?? "GET";
  if (method === "PUT") return savedAs(name, opts);
  if (method !== "DELETE") return ok({ name, config: SAVED[name] });
  if (refusal) return refusal;
  served = served.filter((s) => s !== name);
  return ok({ deleted: name });
};

/**
 * @param {string} path
 * @param {FakeRequest} opts
 */
const routes = (path, opts) => {
  if (path === "/api/config" && (opts.method ?? "GET") === "GET") return ok({ generation: 0, fields: fieldsNow() });
  if (path === "/api/livepresets") return ok({ presets: [], stations: {}, station: LOADED });
  if (path === "/api/matrixmodes") return ok({ presets: {} });
  if (path === "/api/engine") return ok({ engine: RUNNING_HARDWARE, active_config: LOADED });
  if (path.startsWith("/api/preset/")) return presetRoute(decodeURIComponent(path.slice("/api/preset/".length)), opts);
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
  assert.deepEqual([picked.value, copy.value, sent()], [NEW, SAVED[""], ["GET /api/preset/", "GET /api/engine"]]);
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

/** The PUT bodies the store sent, parsed. */
const saves = () =>
  /** @type {Sent[]} */ (w.posts).filter((p) => p.at.startsWith("PUT /api/preset/")).map((p) => p.body);

test("the copy opens clean, reads dirty when the Name typed changes and clean when it is typed back", () => {
  const seen = [dirty.value];
  typed.value = "Evening";
  seen.push(dirty.value);
  typed.value = LOADED;
  seen.push(dirty.value);
  assert.deepEqual(seen, [false, true, false]);
});

test("the copy reads dirty when an answer is written and Discard puts the copy back to what it opened with", () => {
  typed.value = "Evening";
  answers.value = { volume_level: "-5" };
  const seen = [dirty.value];
  discardCopy();
  seen.push(dirty.value, typed.value, answers.value);
  assert.deepEqual(seen, [true, false, LOADED, {}]);
});

/** The state line's `line` for the station picked, after `edit` changes the copy. @param {() => void} edit */
const lineAfter = (edit) => {
  edit();
  return stateNow().line;
};

test("saving the loaded station says it restarts the engine", () => {
  assert.equal(
    lineAfter(() => (typed.value = "Evening")),
    "restarts",
  );
});

test("saving a station that is not loaded says nothing about a restart", async () => {
  await pick(OTHER);
  assert.equal(
    lineAfter(() => (typed.value = "Evening")),
    "dirty",
  );
});

test("Hardware answers that differ from the running engine's say the save restarts the engine", async () => {
  await pick(OTHER);
  assert.equal(
    lineAfter(() => (hardware.value = { ...hardware.value, cuda: "convolution" })),
    "restarts",
  );
});

test("Hardware answers equal to the running engine's say nothing about a restart", async () => {
  await pick(OTHER);
  typed.value = "Evening";
  assert.equal(
    lineAfter(() => (hardware.value = { cuda: RUNNING_HARDWARE.cuda })),
    "dirty",
  );
});

test("Save sends the station it started from and the answers, and no Hardware when none was answered", async () => {
  await pick(OTHER);
  answers.value = { volume_level: "-5" };
  await save();
  await quiesce(w);
  assert.deepEqual(saves(), [{ source: OTHER, answers: { volume_level: "-5" } }]);
});

test("Save sends the Hardware overrides once they were answered", async () => {
  await pick(OTHER);
  hardware.value = { ...hardware.value, cuda: "convolution" };
  await save();
  await quiesce(w);
  assert.deepEqual(saves(), [
    {
      source: OTHER,
      answers: {},
      hardware: { cuda: "convolution", multicore: "auto", ecores: "default", cuda_dev: "-1", cuda_cdev: "-1" },
    },
  ]);
});

test("Save under a changed Name lands on the saved station with the copy clean", async () => {
  await pick(OTHER);
  typed.value = "Evening";
  await save();
  await quiesce(w);
  assert.deepEqual(
    [picked.value, stations(), typed.value, dirty.value],
    ["Evening", [LOADED, SPARE, "Evening"], "Evening", false],
  );
});

test("a New station saved under its typed name is picked afterwards", async () => {
  await pick(NEW);
  typed.value = "Morning";
  await save();
  await quiesce(w);
  assert.deepEqual([picked.value, saves()], ["Morning", [{ source: "", answers: {} }]]);
});

test("a failed Save leaves the copy dirty and says why", async () => {
  await pick(OTHER);
  typed.value = "Evening";
  refusal = bad(502, "The daemon did not answer.");
  await save();
  await quiesce(w);
  assert.deepEqual([picked.value, dirty.value, stationError.value], [OTHER, true, "The daemon did not answer."]);
});

test("the answers and a Save stage nothing in the pending buffer", async () => {
  await pick(OTHER);
  answers.value = { volume_level: "-5" };
  await save();
  await quiesce(w);
  assert.deepEqual(
    sent().filter((at) => at.includes("/api/config/")),
    [],
  );
});
