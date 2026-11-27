// The Station builder's store: opening on the loaded station, the picker's entries, the builder's own copy of the
// station picked (its saved settings, or the running config for New station, the Name typed, the answers and the
// Hardware answers, never the shared pending buffer), what Save costs, saving, and deleting a station other than the
// loaded one.

import { computed, signal } from "@preact/signals";
import { NEW, savePlan, stateOf } from "../../../model/builders/builder.js";
import { api } from "../../../lib/api.js";
import { FAILED, op, opErrorText } from "../../core/ops.js";
import { refreshReadings } from "../../core/readings.js";
import { refreshLivePresets } from "../../live/presets.js";
import { hydrateMatrixModes } from "../../matrix/mode.js";
import { cancelAsk, confirm, refused } from "./shell.js";
import { home, stations } from "./snapshot.js";
import { STATION_COPY } from "./station-data.js";

const station = op("station", { alert: null });

/** The station picked: a saved station's name, or NEW. */
export const picked = signal(NEW);
/** The builder's own copy of the station picked: its settings in form-field terms, null until read. */
export const copy = signal(/** @type {Record<string, string> | null} */ (null));
/** The sentence the last failed read, save or delete left, or "". */
export const stationError = opErrorText(station);

/** The engine attributes the Hardware step writes. */
const HARDWARE_ANSWERS = ["cuda", "multicore", "ecores", "cuda_dev", "cuda_cdev"];

/** @typedef {Record<string, string>} Answers */
/** @typedef {{ name: string, answers: Answers, hardware: Answers }} Opened  what the station was opened with */

/** The Name typed in the builder's copy. */
export const typed = signal("");
/** The config fields the steps answered, written over the copy's settings by a save. */
export const answers = signal(/** @type {Answers} */ ({}));
/** The Hardware answers: the engine attributes, opened as the running engine holds them. */
export const hardware = signal(/** @type {Answers} */ ({}));
/** What the engine runs now of the Hardware attributes. */
const running = signal(/** @type {Answers} */ ({}));
/** What the station shown was opened with; the copy reads dirty when it differs from this. */
const opened = signal(/** @type {Opened} */ ({ name: "", answers: {}, hardware: {} }));

/**
 * Whether two answer sets hold the same entries.
 *
 * @param {Answers} a
 * @param {Answers} b
 * @returns {boolean}
 */
const same = (a, b) => JSON.stringify(Object.entries(a).sort()) === JSON.stringify(Object.entries(b).sort());

/** Whether the copy differs from what the station shown was opened with, in its Name or its answers. */
export const dirty = computed(
  () =>
    typed.value !== opened.value.name ||
    !same(answers.value, opened.value.answers) ||
    !same(hardware.value, opened.value.hardware),
);

/** Whether the Hardware answers differ from what the engine runs. */
const hardwareChanged = () => Object.entries(hardware.value).some(([key, value]) => running.value[key] !== value);

/**
 * The state line and the Discard and Save switches: saving restarts the engine for the loaded station or new Hardware.
 *
 * @returns {import("../../../model/builders/builder.js").State}
 */
export const stateNow = () =>
  stateOf({
    dirty: dirty.value,
    isNew: picked.value === NEW,
    ticked: true,
    restarts: picked.value === home() || hardwareChanged(),
    live: picked.value === home(),
  });

/**
 * Type `name` into the copy's Name; the refusal for a missing name clears.
 *
 * @param {string} name
 * @returns {void}
 */
export function setName(name) {
  typed.value = name;
  refused.value = false;
}

/**
 * Put the copy back to what the station shown was opened with; the refusal clears.
 *
 * @returns {void}
 */
export function discardCopy() {
  typed.value = opened.value.name;
  answers.value = opened.value.answers;
  hardware.value = opened.value.hardware;
  refused.value = false;
}

/**
 * The picker's entries: every saved station in the served order, then New station.
 *
 * @returns {string[]}
 */
export const choices = () => [...stations(), NEW];

/**
 * Whether Delete is offered: a saved station other than the loaded one.
 *
 * @returns {boolean}
 */
export const deletable = () => picked.value !== NEW && picked.value !== home();

/**
 * Pick `name` (a saved station, or NEW) and read its settings into the copy: a saved station's own, the running
 * config for New station, with the Hardware the engine runs. The copy opens clean, and the confirm line and the
 * refusal clear.
 *
 * @param {string} name
 * @returns {Promise<void>}
 */
export async function pick(name) {
  picked.value = name;
  cancelAsk();
  refused.value = false;
  const read = await station.run(async () => {
    const [saved, engine] = await Promise.all([api.preset(name === NEW ? "" : name), api.engine()]);
    return { config: saved.config, hardware: hardwareOf(engine?.engine ?? {}) };
  });
  if (read === FAILED || picked.value !== name) return;
  copy.value = read.config;
  running.value = read.hardware;
  opened.value = { name: name === NEW ? "" : name, answers: {}, hardware: read.hardware };
  discardCopy();
}

/**
 * The Hardware attributes an engine reading holds.
 *
 * @param {Record<string, unknown>} engine
 * @returns {Answers}
 */
const hardwareOf = (engine) =>
  Object.fromEntries(HARDWARE_ANSWERS.filter((key) => key in engine).map((key) => [key, String(engine[key])]));

/**
 * Open on the loaded station, else on New station when none is saved.
 *
 * @returns {Promise<void>}
 */
export const openStationBuilder = () => pick(stations().length ? home() : NEW);

/**
 * Re-read what the plate shows of the stations.
 *
 * @returns {Promise<boolean>}  whether the re-read held
 */
async function reread() {
  const read = await station.run(() => Promise.all([refreshReadings(), refreshLivePresets(), hydrateMatrixModes()]));
  return read !== FAILED;
}

/**
 * The station Save writes: one PUT carrying the station the copy started from (empty for New station), the answers and
 * the Hardware answers once they differ from what the engine runs, then a re-read of the stations and a landing on the
 * saved one with the copy clean. A refused save leaves the copy dirty and its reason on the failure line.
 *
 * @param {string} name
 * @returns {Promise<void>}
 */
async function write(name) {
  const body = {
    source: picked.value === NEW ? "" : picked.value,
    answers: answers.value,
    ...(same(hardware.value, opened.value.hardware) ? {} : { hardware: hardware.value }),
  };
  const saved = await station.run(() => api.saveStation(name, body));
  if (saved !== FAILED && (await reread())) await pick(saved.name);
}

/**
 * Save the copy: refuse with no name, ask before overwriting another station of that name, else write.
 *
 * @returns {Promise<void>}
 */
export async function save() {
  const name = typed.value.trim();
  const book = { "": Object.fromEntries(stations().map((n) => [n, true])) };
  const plan = savePlan(book, { st: "", name: picked.value }, name, [""]);
  if (plan === "refuse") refused.value = true;
  else if (plan === "ask") confirm(STATION_COPY.overwrite(name), () => void write(name));
  else await write(name);
}

/**
 * Delete the station picked and the records under its name, re-read what the plate shows of the stations, and land
 * on the loaded station; a failure leaves the station picked.
 *
 * @returns {Promise<void>}
 */
async function remove() {
  const name = picked.value;
  if ((await station.run(() => api.deleteStation(name))) === FAILED) return;
  if (await reread()) await openStationBuilder();
}

/**
 * Ask to delete the station picked; it goes on confirm.
 *
 * @returns {void}
 */
export function askDelete() {
  confirm(STATION_COPY.deleteQuestion(picked.value), () => void remove());
}
