// The Station builder's store: opening on the loaded station, the picker's entries, the builder's own copy of the
// station picked (its saved settings, or the running config for New station, never the shared pending buffer), and
// deleting a station other than the loaded one.

import { signal } from "@preact/signals";
import { NEW } from "../../../model/builders/builder.js";
import { api } from "../../../lib/api.js";
import { FAILED, op, opErrorText } from "../../core/ops.js";
import { refreshReadings } from "../../core/readings.js";
import { refreshLivePresets } from "../../live/presets.js";
import { hydrateMatrixModes } from "../../matrix/mode.js";
import { cancelAsk, confirm } from "./shell.js";
import { home, stations } from "./snapshot.js";
import { STATION_COPY } from "./station-data.js";

const station = op("station", { alert: null });

/** The station picked: a saved station's name, or NEW. */
export const picked = signal(NEW);
/** The builder's own copy of the station picked: its settings in form-field terms, null until read. */
export const copy = signal(/** @type {Record<string, string> | null} */ (null));
/** The sentence the last failed read or delete left, or "". */
export const stationError = opErrorText(station);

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
 * config for New station. The confirm line clears.
 *
 * @param {string} name
 * @returns {Promise<void>}
 */
export async function pick(name) {
  picked.value = name;
  cancelAsk();
  const read = await station.run(async () => (await api.preset(name === NEW ? "" : name)).config);
  if (read !== FAILED && picked.value === name) copy.value = read;
}

/**
 * Open on the loaded station, else on New station when none is saved.
 *
 * @returns {Promise<void>}
 */
export const openStationBuilder = () => pick(stations().length ? home() : NEW);

/**
 * Delete the station picked and the records under its name, re-read what the plate shows of the stations, and land
 * on the loaded station; a failure leaves the station picked.
 *
 * @returns {Promise<void>}
 */
async function remove() {
  const name = picked.value;
  if ((await station.run(() => api.deleteStation(name))) === FAILED) return;
  await station.run(() => Promise.all([refreshReadings(), refreshLivePresets(), hydrateMatrixModes()]));
  await openStationBuilder();
}

/**
 * Ask to delete the station picked; it goes on confirm.
 *
 * @returns {void}
 */
export function askDelete() {
  confirm(STATION_COPY.deleteQuestion(picked.value), () => void remove());
}
