// Behavioral suite for hqptuner/static/store/faceplate/builders/station.js: the Station builder's store. Opening on the
// loaded station, the picker's entries, switching filling the builder's own copy from the station's saved read and New
// from the running read, Delete offered only for a saved station that is not the loaded one, a confirmed Delete calling
// the route and landing on the loaded station, and a failed Delete keeping the pick. Saving: the copy holds the Name
// typed and the answers and reads dirty when either differs from what the station was opened with, Discard puts them
// back, the state line says what Save costs, Save sends the start station, the answers and the Hardware overrides, lands
// on the saved name with the copy clean, and a failed Save leaves the copy dirty. The answers never reach the pending
// buffer. The steps: an answer written into the copy and read back over what the station saved, each rail entry reading
// the step's answer, and New station opening on IPv4 whatever the running config holds.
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
import { CUDA, DISCOVERY, ECORES, ISO_LEVELS, MODES } from "../../../../hqptuner/static/store/schema/options.js";
import { STATION_COPY } from "../../../../hqptuner/static/store/faceplate/builders/station-data.js";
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
  fieldOf,
  setField,
  railReading,
  ask,
  asked,
  limits,
  backendKey,
} from "../../../../hqptuner/static/store/faceplate/builders/station.js";
import { fieldReading, seedReadings } from "../../support/readings.js";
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
/** A station on the network backend, and the device the daemon's log announces for it. */
const NAA_STATION = "Naa";
const NAA_DEVICE = "naa.local/Dac";
/** Stations holding Fixed volume off and IPv4, and Auto headroom with IPv6. */
const ADJUSTABLE = "Adjustable";
const FIXED = "Fixed";

/** The Discovery option the daemon's own IPv4 and IPv6 values name. */
const IPV4 = DISCOVERY[0];
const IPV6 = DISCOVERY[1];

/** Each station's saved settings, by name; the empty name is the running config. @type {Record<string, Record<string, string>>} */
const SAVED = {
  [LOADED]: { volume_level: "-20" },
  [OTHER]: { volume_level: "-30" },
  [SPARE]: { volume_level: "-40", net_ipv6: IPV6.value },
  "": { volume_level: "-10", net_ipv6: "1" },
  [NAA_STATION]: { backend: "network", net_device: NAA_DEVICE },
  [ADJUSTABLE]: { fixed_volume_enabled: "0", volume_fixed: "0", net_ipv6: "0" },
  [FIXED]: { fixed_volume_enabled: "0", volume_fixed: "2", net_ipv6: "1" },
};

/** The backends and devices the daemon's form lists. */
const BACKENDS = [
  { value: "network", label: "Network Audio" },
  { value: "alsa", label: "ALSA" },
];
const ALSA_DEVICES = [{ value: "hw:2", label: "USB Audio: Dac One" }];
/** The devices the form lists for a macOS daemon's CoreAudio and a Windows daemon's WASAPI. */
const LOCAL_DEVICES = { coreaudio: [{ value: "3", label: "Dac Two" }], wasapi: [{ value: "w1", label: "Dac Three" }] };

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

/** The announcement the daemon's log holds now, as /api/config serves it; null for none. @type {Record<string, unknown> | null} */
let announced = null;

/** The /api/config fields the wire serves now: the stations and the loaded one. */
const fieldsNow = () => ({
  ...(announced ? { device_caps: { value: announced, readonly: true } } : {}),
  active_preset: { value: LOADED, readonly: true },
  profiles: { value: { options: [{ value: "" }, ...served.map((value) => ({ value }))] }, readonly: true },
  backend: fieldReading("alsa", { choices: BACKENDS }),
  alsa_device: fieldReading("hw:2", { choices: ALSA_DEVICES }),
  coreaudio_device: fieldReading("", { choices: LOCAL_DEVICES.coreaudio }),
  wasapi_device: fieldReading("", { choices: LOCAL_DEVICES.wasapi }),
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
  announced = null;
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
  assert.deepEqual([picked.value, saves()], ["Morning", [{ source: "", answers: { net_ipv6: IPV4.value } }]]);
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

test("an answer written is read back over what the station saved, and reads dirty", async () => {
  await pick(OTHER);
  setField("volume_level", "-5");
  assert.deepEqual([fieldOf("volume_level"), copy.value?.volume_level, dirty.value], ["-5", "-30", true]);
});

test("a setting no answer names reads as the station saved it", async () => {
  await pick(OTHER);
  assert.equal(fieldOf("volume_level"), SAVED[OTHER].volume_level);
});

test("each answered step reads its answer on the rail", async () => {
  await pick(OTHER);
  typed.value = "Den";
  setField("backend", "alsa");
  setField("alsa_device", ALSA_DEVICES[0].value);
  setField("net_ipv6", IPV6.value);
  assert.deepEqual(["name", "backend", "device"].map(railReading), ["Den", BACKENDS[1].label, "Dac One"]);
});

/** The wire serves an announcement of `rates` for `device`, and a station on the network backend is opened. @param {string} device @param {number[]} rates @param {string} [name] */
async function openAnnounced(device, rates, name = NAA_STATION) {
  announced = { device, pcm_rates: rates, dsd_rates: [6144000] };
  await seedReadings(fieldsNow(), 0);
  await pick(name);
}

/** What the Connection step opened with: its answer and the limits, and whether the copy reads edited. */
const connectionOpened = () => [asked.value.connection, limits.value, dirty.value];

test("a station whose device announced a PCM rate above 4x opens with Connection answered USB or I2S and its limits set", async () => {
  await openAnnounced(NAA_DEVICE, [44100, 48000, 352800]);
  assert.deepEqual(connectionOpened(), ["usb", { pcm: 8 * 48000, sdm: 128 * 48000 }, false]);
});

test("a station with no announcement, another device's or nothing above 4x opens with Connection unanswered", async () => {
  const opened = [];
  await pick(NAA_STATION);
  opened.push(connectionOpened());
  await openAnnounced("naa.local/Other", [44100, 48000, 352800]);
  opened.push(connectionOpened());
  await openAnnounced(NAA_DEVICE, [44100, 48000, 176400, 192000]);
  opened.push(connectionOpened());
  assert.deepEqual(opened, Array(3).fill([undefined, {}, false]));
});

test("New station opens with Connection answered when the announcement names the running config's device", async () => {
  const running = SAVED[""];
  SAVED[""] = { ...running, backend: "network", net_device: NAA_DEVICE };
  try {
    await openAnnounced(NAA_DEVICE, [44100, 48000, 352800], NEW);
    assert.equal(asked.value.connection, "usb");
  } finally {
    SAVED[""] = running;
  }
});

/** The questions Volume, IPv6, GPU and E-cores hold, as the opened station lit them. */
const lit = () => ["volume", "ipv6", "gpu", "ecores"].map((id) => asked.value[id]);

test("a station opens with Volume and IPv6 lit from the settings it holds and the Hardware questions from the engine", async () => {
  const opened = [];
  for (const name of [ADJUSTABLE, FIXED]) {
    await pick(name);
    opened.push(lit());
  }
  assert.deepEqual(opened, [
    ["yes", "no", "yes", "no"],
    ["no", "yes", "yes", "no"],
  ]);
});

test("a station holding none of those settings leaves Volume and IPv6 unlit, and New station opens on IPv4 lit No", async () => {
  const opened = [];
  for (const name of [OTHER, NEW]) {
    await pick(name);
    opened.push(lit().slice(0, 2));
  }
  assert.deepEqual(opened, [
    [undefined, undefined],
    [undefined, "no"],
  ]);
});

test("opening a station with its questions lit leaves the copy clean, Save with nothing new to write and Hardware as the engine runs it", async () => {
  await pick(FIXED);
  assert.deepEqual(
    [dirty.value, stateNow().saveOff, answers.value, hardware.value],
    [false, true, {}, { cuda: "1", multicore: "auto", ecores: "default", cuda_dev: "-1", cuda_cdev: "-1" }],
  );
});

test("a station holding Auto at −6 dB opens with the clipped question answered Yes and the copy clean", async () => {
  await pick(FIXED);
  assert.deepEqual([asked.value.clipped, dirty.value, stateNow().saveOff], ["yes", false, true]);
});

test("a step with no answer yet reads empty on the rail", async () => {
  await pick(OTHER);
  assert.deepEqual(["connection", "rates", "bits", "volume"].map(railReading), ["", "", "", ""]);
});

test("Connection reads the label of the answer given, without its line", () => {
  ask("connection", "coax");
  assert.equal(railReading("connection"), STATION_COPY.connection.answers.coax.label);
});

test("Volume reads Adjustable for Yes and Fixed with its level for No at −3 dB", () => {
  ask("volume", "yes");
  const yes = railReading("volume");
  ask("volume", "no");
  setField("fixed_volume_enabled", "0");
  setField("volume_fixed", ISO_LEVELS[1].value);
  assert.deepEqual(
    [yes, railReading("volume")],
    [STATION_COPY.volume.reading?.adjustable, STATION_COPY.volume.reading?.fixed(ISO_LEVELS[1].label)],
  );
});

test("Output mode reads the label of the mode the copy holds", () => {
  const read = MODES.map(({ value }) => {
    setField("mode", value);
    return railReading("mode");
  });
  assert.deepEqual(
    read,
    MODES.map(({ label }) => label),
  );
});

test("Output mode reads empty while the copy holds no mode", async () => {
  await pick(OTHER);
  assert.equal(railReading("mode"), "");
});

test("Rates reads the PCM tier and the DSD tier the copy holds", () => {
  setField("pcm_rate", "384000");
  setField("sdm_rate", "6144000");
  assert.equal(railReading("rates"), "8x · DSD128");
});

/** Put both tiers in the copy, 8x and DSD128, on output mode `mode`. @param {string} mode */
function bothTiersOn(mode) {
  setField("pcm_rate", "384000");
  setField("sdm_rate", "6144000");
  setField("mode", mode);
}

test("Rates reads only the PCM tier on a PCM station", () => {
  bothTiersOn("pcm");
  assert.equal(railReading("rates"), "8x");
});

test("Rates reads only the DSD tier on an SDM station", () => {
  bothTiersOn("sdm");
  assert.equal(railReading("rates"), "DSD128");
});

test("Rates reads both tiers joined on an Auto station", () => {
  bothTiersOn("auto");
  assert.equal(railReading("rates"), "8x · DSD128");
});

test("Rates reads the one tier it holds when the other is not set", () => {
  setField("pcm_rate", "96000");
  assert.equal(railReading("rates"), "2x");
});

test("DAC bits · Gain reads the bits and the gain with its unit", () => {
  setField("backend", "alsa");
  setField("alsa_bits", "24");
  setField("gain_comp", "-3");
  assert.equal(railReading("bits"), "24 · -3 dB");
});

test("a CoreAudio or WASAPI station reads its own device and DAC bits, and its DoP is that backend's", () => {
  setField("alsa_bits", "16");
  const read = /** @type {const} */ (["coreaudio", "wasapi"]).map((backend, i) => {
    setField("backend", backend);
    setField(`${backend}_device`, LOCAL_DEVICES[backend][0].value);
    setField(`${backend}_bits`, ["24", "32"][i]);
    return [railReading("device"), railReading("bits"), backendKey("dop")];
  });
  assert.deepEqual(read, [
    ["Dac Two", "24", "coreaudio_dop"],
    ["Dac Three", "32", "wasapi_dop"],
  ]);
});

test("Hardware reads the CUDA offload and the E-core allocation in Settings' labels", async () => {
  await pick(OTHER);
  const label = (/** @type {{ value: string, label: string }[]} */ list, /** @type {string} */ value) =>
    list.find((o) => o.value === value)?.label;
  const opened = railReading("hardware");
  hardware.value = { ...hardware.value, cuda: "convolution", ecores: "pool" };
  assert.deepEqual(
    [opened, railReading("hardware")],
    [`${label(CUDA, "1")} · ${label(ECORES, "default")}`, `${label(CUDA, "convolution")} · ${label(ECORES, "pool")}`],
  );
});

test("New station opens on IPv4 whatever the running config holds, and the copy keeps what it read", async () => {
  await pick(NEW);
  assert.deepEqual(
    [fieldOf("net_ipv6"), copy.value?.net_ipv6, answers.value],
    [IPV4.value, "1", { net_ipv6: IPV4.value }],
  );
});

test("a station saved already holds its own IPv6 answer, not IPv4", async () => {
  await pick(SPARE);
  assert.equal(fieldOf("net_ipv6"), IPV6.value);
});

test("the steps' answers stage nothing in the pending buffer", async () => {
  await pick(NEW);
  setField("backend", "network");
  setField("net_ipv6", IPV6.value);
  assert.deepEqual(
    sent().filter((at) => at.includes("/api/config/")),
    [],
  );
});
