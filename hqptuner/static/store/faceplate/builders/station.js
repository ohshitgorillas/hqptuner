// The Station builder's store: opening on the loaded station, the picker's entries, the builder's own copy of the
// station picked (its saved settings, or the running config for New station, the Name typed, the answers and the
// Hardware answers, never the shared pending buffer), the page showing, what the rail reads for each step, what Save
// costs, saving, and deleting a station other than the loaded one.

import { computed, signal } from "@preact/signals";
import { NEW, OVERVIEW, savePlan, stateOf } from "../../../model/builders/builder.js";
import {
  announcedLimits,
  answerLabel,
  hardwareOf,
  joined,
  labelIn,
  openedAsks,
  same,
  volumeModeOf,
} from "../../../model/builders/station.js";
import { deviceParts } from "../../../model/gauges/output.js";
import { api } from "../../../lib/api.js";
import { truthy } from "../../../lib/coerce.js";
import { FAILED, op, opErrorText } from "../../core/ops.js";
import { metadataValue, refreshReadings } from "../../core/readings.js";
import { refreshLivePresets } from "../../live/presets.js";
import { hydrateMatrixModes } from "../../matrix/mode.js";
import { fixedVolumeMode } from "../../schema/gray.js";
import { CUDA, DISCOVERY, DSD_RATES, ECORES, ISO_LEVELS, MODES, PCM_RATES } from "../../schema/options.js";
import { schema } from "../../schema.js";
import { rowOptions } from "../drawer.js";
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

/** The backend values the walk tells apart, as the daemon's form names them. */
export const NETWORK = "network";

/** The device field of each backend the walk writes a device for. */
export const DEVICE_FIELD = { [NETWORK]: "net_device", alsa: "alsa_device" };

/** IPv4, the Discovery option a New station starts on, and +IPv6, the one a kept IPv6 check writes. */
export const [IPV4, IPV6] = DISCOVERY.map((o) => o.value);

/** @typedef {Record<string, string>} Answers */
/** @typedef {{ name: string, answers: Answers, hardware: Answers }} Opened  what the station was opened with */

/** The Name typed in the builder's copy. */
export const typed = signal("");
/** The config fields the steps answered, written over the copy's settings by a save. */
export const answers = signal(/** @type {Answers} */ ({}));
/** The Hardware answers: the engine attributes, opened as the running engine holds them. */
export const hardware = signal(/** @type {Answers} */ ({}));
/** The answer each step's choice lines hold lit, by step id: a question's answer is not a config field, so never saved. */
export const asked = signal(/** @type {Record<string, string>} */ ({}));
/** The dial's menus, each tier's 48k member, lowest first, which the Connection answers' limits are read from. */
export const TIERS = { pcm: PCM_RATES.map((o) => o.value), sdm: DSD_RATES.map((o) => o.value) };
/** The rate limits the Connection answer fixed, hatched beyond on the Rates step's dial; empty while it fixed none. */
export const limits = signal(/** @type {import("../../../model/builders/station.js").Limits} */ ({}));
/** The page showing: the overview, or a step's id. */
export const page = signal(OVERVIEW);
/** Whether the NAA bring-up is open on the Device step: the user's choice, or null while it opens by itself. */
export const bringUp = signal(/** @type {boolean | null} */ (null));
/** The listings the Device step has included, by their values. */
export const included = signal(/** @type {string[]} */ ([]));
/** What the engine runs now of the Hardware attributes. */
const running = signal(/** @type {Answers} */ ({}));
/** What the station shown was opened with; the copy reads dirty when it differs from this. */
const opened = signal(/** @type {Opened} */ ({ name: "", answers: {}, hardware: {} }));

/** Whether the copy differs from what the station shown was opened with, in its Name or its answers. */
export const dirty = computed(
  () =>
    typed.value !== opened.value.name ||
    !same(answers.value, opened.value.answers) ||
    !same(hardware.value, opened.value.hardware),
);

/**
 * Setting `name` as the copy holds it: the answer written over what the station saved, else what it saved.
 *
 * @param {string} name  the setting's form field
 * @returns {string}
 */
export const fieldOf = (name) => answers.value[name] ?? copy.value?.[name] ?? "";

/**
 * Write `value` as the copy's answer for the setting `name`.
 *
 * @param {string} name  the setting's form field
 * @param {string} value
 * @returns {void}
 */
export function setField(name, value) {
  if (name === "backend" && value !== fieldOf(name)) included.value = [];
  answers.value = { ...answers.value, [name]: value };
}

/**
 * Fix the rate limits `fixed` names: the dial hatches beyond them and each band's rate is written at its limit. A band
 * with no limit, or one that carries none, writes no rate.
 *
 * @param {import("../../../model/builders/station.js").Limits} fixed
 * @returns {void}
 */
export function setLimits(fixed) {
  limits.value = fixed;
  if (fixed.pcm) setField("pcm_rate", String(fixed.pcm));
  if (fixed.sdm) setField("sdm_rate", String(fixed.sdm));
}

/**
 * Write the Hardware answers: the engine's attributes as the station was opened with them, the ones the answers resolve
 * to written over them.
 *
 * @param {Record<string, string>} overrides
 * @returns {void}
 */
export function setHardwareAnswers(overrides) {
  hardware.value = { ...opened.value.hardware, ...overrides };
}

/**
 * Light `answer` on step `id`'s choice lines.
 *
 * @param {string} id
 * @param {string} answer
 * @returns {void}
 */
export function ask(id, answer) {
  asked.value = { ...asked.value, [id]: answer };
}

/**
 * Show page `id`: the overview, or a step.
 *
 * @param {string} id
 * @returns {void}
 */
export function show(id) {
  page.value = id;
}

/**
 * Open the NAA bring-up where the Device step shows it.
 *
 * @returns {void}
 */
export function openBringUp() {
  bringUp.value = true;
  page.value = "device";
}

/**
 * The setting `suffix` of the backend the copy is on: `net_dop` on the network backend, `alsa_dop` otherwise.
 *
 * @param {string} suffix
 * @returns {string}
 */
export const backendKey = (suffix) => `${fieldOf("backend") === NETWORK ? "net" : "alsa"}_${suffix}`;

/** The device field of the backend the copy is on; empty where the backend lists no devices. */
export const deviceField = () => /** @type {Record<string, string>} */ (DEVICE_FIELD)[fieldOf("backend")] ?? "";

/**
 * The name the device written in the copy goes by in its listing, else its value; empty with none written.
 *
 * @returns {string}
 */
function deviceAnswer() {
  const key = deviceField();
  const value = key && fieldOf(key);
  if (!value) return "";
  const hit = rowOptions(key).find((o) => String(o.value) === value);
  return hit ? deviceParts(key === DEVICE_FIELD[NETWORK] ? "network" : "alsa", String(hit.label)).main : value;
}

/** The level the copy fixes the volume at, as it reads: a Manual level with its unit, else Auto headroom's level. */
const fixedLevel = () =>
  volumeModeOf(fieldOf, fixedVolumeMode) === "manual"
    ? `${fieldOf("fixed_volume")} ${schema.fixed_volume.unit}`
    : labelIn(ISO_LEVELS, fieldOf("volume_fixed"));

/**
 * Each step's answer as the copy holds it: an answer's own label, an option's label, a value with its unit, and Volume's
 * own reading. A step with no answer yet reads nothing.
 *
 * @type {Record<string, () => string>}
 */
const ANSWER = {
  name: () => typed.value,
  backend: () => labelIn(rowOptions("backend"), fieldOf("backend")),
  device: deviceAnswer,
  connection: () => answerLabel(STATION_COPY.connection.answers, asked.value.connection),
  mode: () => labelIn(MODES, fieldOf("mode")),
  rates: () => joined(labelIn(PCM_RATES, fieldOf("pcm_rate")), labelIn(DSD_RATES, fieldOf("sdm_rate"))),
  bits: () =>
    joined(fieldOf(backendKey("bits")), fieldOf("gain_comp") && `${fieldOf("gain_comp")} ${schema.gain_comp.unit}`),
  volume: () => {
    const { adjustable, fixed } = STATION_COPY.volume.reading;
    return answerLabel({ yes: adjustable, no: fixed(fixedLevel()) }, asked.value.volume);
  },
  hardware: () => joined(labelIn(CUDA, hardware.value.cuda), labelIn(ECORES, hardware.value.ecores)),
};

/**
 * What the rail reads for step `id`: its answer, empty while it has none.
 *
 * @param {string} id
 * @returns {string}
 */
export const railReading = (id) => ANSWER[id]?.() ?? "";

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
    // the loaded station, or Hardware answers that differ from what the engine runs
    restarts: picked.value === home() || !same({ ...running.value, ...hardware.value }, running.value),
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

/** Counts the copy's resets, so an answer that left for an earlier copy can tell it landed after one. */
let epoch = 0;

/**
 * The copy's reset count now.
 *
 * @returns {number}
 */
export const copyEpoch = () => epoch;

/**
 * Put the copy back to what the station shown was opened with; the refusal clears.
 *
 * @returns {void}
 */
export function discardCopy() {
  epoch += 1;
  typed.value = opened.value.name;
  answers.value = opened.value.answers;
  hardware.value = opened.value.hardware;
  asked.value = {};
  limits.value = {};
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
 * config for New station, with the Hardware the engine runs. The questions the settings already answer open lit, the
 * copy opens clean, and the confirm line and the refusal clear.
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
  opened.value = {
    name: name === NEW ? "" : name,
    answers: name === NEW ? { net_ipv6: IPV4 } : {},
    hardware: read.hardware,
  };
  included.value = [];
  bringUp.value = null;
  discardCopy();
  const mode = volumeModeOf(fieldOf, fixedVolumeMode);
  const held = { mode, level: fieldOf("volume_fixed"), discovery: fieldOf("net_ipv6"), running: read.hardware };
  asked.value = openedAsks(held, { ipv4: IPV4, ipv6: IPV6, levels: ISO_LEVELS.map((o) => o.value) });
  const fixed = heldLimits();
  if (!fixed) return;
  ask("connection", "usb");
  limits.value = fixed;
}

/** The announcement the app holds, and the device it must name to be the copy's: the network device, none elsewhere. */
export const held = () => ({
  caps: /** @type {import("../../narrow/devicecaps.js").DeviceCaps | null} */ (metadataValue("device_caps")),
  device: fieldOf("backend") === NETWORK ? fieldOf("net_device") : "",
});

/** The limits the held announcement fixes for the copy's device; null where it fixes none. */
export const heldLimits = () => announcedLimits(held().caps, held().device, TIERS, truthy(fieldOf("net_dop")));

/**
 * Open on the loaded station, else on New station when none is saved.
 *
 * @returns {Promise<void>}
 */
export function openStationBuilder() {
  page.value = OVERVIEW;
  return pick(stations().length ? home() : NEW);
}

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
