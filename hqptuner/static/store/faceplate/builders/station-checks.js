// The Station builder's checks: each runs when it is tapped, whatever is playing, and is never refused or held. While a
// check runs its state names the running lines the wizard prints; when the answer lands it holds the verdict line, the
// answer and the server's readback; a refused call ends in a failure that says why. A check writes nothing into the
// builder's copy: each step decides what a verdict writes. No URL hash is read. The Device step's listings, which
// Refresh devices answers, are here too, with whether the disambiguation check has run on the two included, and what
// the Backend step's answers write.

import { signal } from "@preact/signals";
import { api } from "../../../lib/api.js";
import { failText } from "../../../lib/errtext.js";
import { takes48kDsd } from "../../../model/builders/station.js";
import { groupDevices } from "../../../model/gauges/output.js";
import { refreshReadings } from "../../core/readings.js";
import { rowOptions } from "../drawer.js";
import { STATION_COPY } from "./station-data.js";
import {
  NETWORK,
  ask,
  asked,
  backendKey,
  bringUp,
  deviceField,
  fieldOf,
  held,
  included,
  page,
  setField,
  show,
} from "./station.js";

/**
 * One check's state: `idle` before a tap, `running` with the lines the wizard prints, `done` with its verdict line, its
 * answer and the readback the server sent, or `failed` with the reason.
 *
 * @typedef {object} CheckState
 * @property {"idle" | "running" | "done" | "failed"} phase
 * @property {string[]} lines  the running lines, in the order the wizard prints them
 * @property {string} verdict  the verdict line; empty before the answer lands
 * @property {unknown} answer  what the check observed
 * @property {unknown} readback  the server's readback beside the answer
 * @property {string} why  the reason a refused call gives; empty otherwise
 */

/** @typedef {"refresh" | "ipv6" | "usb" | "connection"} Kind */

/** @type {CheckState} */
const IDLE = { phase: "idle", lines: [], verdict: "", answer: null, readback: null, why: "" };

/** The reasons the USB check gives for failing, as the wizard words them. */
const USB_WHY = /** @type {Record<string, string>} */ ({
  "both listings are gone": STATION_COPY.usb.bothGone,
  "neither listing is gone": STATION_COPY.usb.neitherGone,
});

/**
 * What each check calls, the lines it prints while it runs, and the verdict line its answer reads as.
 *
 * @type {Record<Kind, { call: (body?: any) => Promise<any>, running: string[], verdict: (answer: any) => string }>}
 */
const CHECKS = {
  refresh: { call: api.checkRefreshDevices, running: [STATION_COPY.refreshing], verdict: () => "" },
  ipv6: {
    call: api.checkIpv6,
    running: STATION_COPY.ipv6.running,
    verdict: (answer) => (answer ? STATION_COPY.ipv6.confirmed : STATION_COPY.ipv6.failed),
  },
  usb: {
    call: api.checkUsbListings,
    running: [STATION_COPY.usb.running],
    verdict: (answer) =>
      "device" in answer
        ? STATION_COPY.usb.found
        : STATION_COPY.usb.failed(USB_WHY[answer.reason] ?? String(answer.reason)),
  },
  connection: {
    call: api.checkConnection,
    running: [STATION_COPY.connection.checking],
    verdict: () => STATION_COPY.connection.got,
  },
};

/** Each check's state. */
const states = signal(/** @type {Partial<Record<Kind, CheckState>>} */ ({}));

/** The tap each check last had, so an answer to an earlier tap does not overwrite a later one. */
const taps = /** @type {Record<string, number>} */ ({});

/**
 * Check `kind`'s state.
 *
 * @param {Kind} kind
 * @returns {CheckState}
 */
export const checkOf = (kind) => states.value[kind] ?? IDLE;

/**
 * Hold `state` as check `kind`'s.
 *
 * @param {Kind} kind
 * @param {Partial<CheckState>} state
 */
const hold = (kind, state) => {
  states.value = { ...states.value, [kind]: { ...IDLE, ...state } };
};

/**
 * Forget every check's state: each reads idle again, and an answer still out for any check is dropped when it lands.
 *
 * @returns {void}
 */
export function clearChecks() {
  for (const kind of Object.keys(CHECKS)) taps[kind] = (taps[kind] ?? 0) + 1;
  states.value = {};
}

/**
 * Run check `kind` now: its state names the running lines, then holds the verdict or the failure. Whatever is playing,
 * and whether or not the check already runs, the route is called. Resolves true when the call settled as the check's
 * latest, false when a later tap or a clear superseded it.
 *
 * @param {Kind} kind
 * @param {object} [body]  what the route is asked
 * @returns {Promise<boolean>}
 */
export async function runCheck(kind, body) {
  const { call, running, verdict } = CHECKS[kind];
  const tap = (taps[kind] = (taps[kind] ?? 0) + 1);
  hold(kind, { phase: "running", lines: running });
  try {
    const result = await call(body);
    if (taps[kind] !== tap) return false;
    hold(kind, {
      phase: "done",
      lines: running,
      verdict: verdict(result.answer),
      answer: result.answer,
      readback: result.readback ?? result.restored ?? null,
    });
    return true;
  } catch (caught) {
    if (taps[kind] !== tap) return false;
    hold(kind, { phase: "failed", lines: running, why: failText(STATION_COPY.checkFailed, caught) });
    return true;
  }
}

/**
 * Whether the copy's device takes 48 kHz-family DSD, read from the DSD rates already known: the Connection check's
 * answer once it has landed, else the held announcement where it names the copy's device; "" while neither is known.
 * Nothing is asked of the daemon for it.
 *
 * @returns {"yes" | "no" | "nothing" | ""}
 */
export function dsdAt48k() {
  const check = checkOf("connection");
  if (check.phase === "done") return takes48kDsd(/** @type {{ dsd_rates: number[] } | null} */ (check.answer));
  const { caps, device } = held();
  return caps?.device === device ? takes48kDsd(caps) : "";
}

/**
 * Write the 48 kHz DSD answer as the copy's any-DSD setting: no takes the 48k family out, yes puts it in, and a device
 * that announced nothing, or one whose DSD rates are not known, writes nothing.
 *
 * @returns {void}
 */
export function followDsdAt48k() {
  const answer = dsdAt48k();
  const key = backendKey("anydsd");
  const [without, ...rest] = rowOptions(key);
  if (answer === "no") setField(key, String(without.value));
  if (answer === "yes") setField(key, String(rest[rest.length - 1].value));
}

/**
 * The listings the Device step offers on the copy's backend: those the Refresh devices answer carries for the network
 * backend once it has run, else the daemon's own list for the backend's device field.
 *
 * @returns {{ value: string, label: string }[]}
 */
function listings() {
  const key = deviceField();
  const fresh = checkOf("refresh").answer;
  if (fieldOf("backend") === NETWORK && Array.isArray(fresh)) return fresh;
  return key ? rowOptions(key).map((o) => ({ value: String(o.value), label: String(o.label) })) : [];
}

/**
 * The listings included: the ones ticked, else the device the copy holds.
 *
 * @returns {string[]}
 */
function includedNow() {
  const device = fieldOf(deviceField());
  return included.value.length ? included.value : device ? [device] : [];
}

/**
 * What the well draws: the listings grouped by host, each with whether its include box is ticked.
 *
 * @returns {{ group: string, rows: { value: string, main: string, detail: string, on: boolean }[] }[]}
 */
export function wellView() {
  const list = listings();
  const on = includedNow();
  const kind = fieldOf("backend") === NETWORK ? "network" : "alsa";
  return groupDevices(
    kind,
    list.map((l) => l.label),
  ).map(({ group, rows }) => ({
    group,
    rows: rows.map((r) => ({
      value: list[r.i].value,
      main: r.main,
      detail: r.detail,
      on: on.includes(list[r.i].value),
    })),
  }));
}

/** The backends a device reached directly runs on, as the daemon's form names them. */
const LOCAL = ["alsa", "coreaudio", "wasapi", "asio"];

/** The two backends a Windows daemon offers, the one I don't know chooses first. */
const WINDOWS = ["wasapi", "asio"];

/** The local backends the daemon's form lists, in its order. */
const locals = () =>
  rowOptions("backend")
    .map((o) => String(o.value))
    .filter((b) => LOCAL.includes(b));

/** Whether the direct answer asks which driver: the daemon's form lists both WASAPI and ASIO. */
export const asksDriver = () => WINDOWS.every((b) => locals().includes(b));

/**
 * The Backend answer lit: the one picked, else the network answer for the network backend and the direct one for a
 * local backend.
 *
 * @returns {string}
 */
export function backendLit() {
  const backend = fieldOf("backend");
  return asked.value.backend ?? (backend === NETWORK ? NETWORK : LOCAL.includes(backend) ? "direct" : "");
}

/** The driver answer lit: the one picked, else the WASAPI or ASIO backend the copy holds. */
export const driverLit = () => asked.value.driver ?? (WINDOWS.includes(fieldOf("backend")) ? fieldOf("backend") : "");

/**
 * A Backend answer picked: the network answer writes the network backend, the direct one the local backend the daemon's
 * form lists, or asks which where it lists both WASAPI and ASIO. Nothing is sent to the daemon.
 *
 * @param {string} v
 * @returns {void}
 */
export function pickBackend(v) {
  ask("backend", v);
  if (v === NETWORK) setField("backend", NETWORK);
  else if (!asksDriver()) setField("backend", locals()[0] ?? "");
}

/**
 * A driver answer picked: ASIO writes ASIO; WASAPI and I don't know write WASAPI. Nothing is sent to the daemon.
 *
 * @param {string} v
 * @returns {void}
 */
export function pickDriver(v) {
  ask("driver", v);
  setField("backend", v === "asio" ? "asio" : "wasapi");
}

/** The most listings the Device step includes: the two the disambiguation check compares. */
const TWO = 2;

/** Whether the disambiguation check has run on the listings included; any tick or untick clears it. */
const disambiguated = signal(false);

/**
 * The walk's facts as the copy stands: how many listings are included and whether the disambiguation check has run on
 * them.
 *
 * @returns {import("../../../model/builders/station.js").Pair}
 */
export const facts = () => ({ listed: included.value.length, ran: disambiguated.value });

/**
 * Hold that the disambiguation check has run on the listings included, so the walk passes its page by.
 *
 * @returns {void}
 */
export function disambiguatedNow() {
  disambiguated.value = true;
}

/**
 * Tick or untick the include box of listing `value`. One listing included is written as the station's device; two leave
 * the device to the disambiguation page, whose check compares two, so a third tick unticks the earliest and the latest
 * two stay included.
 *
 * @param {string} value
 * @param {boolean} on
 * @returns {void}
 */
export function include(value, on) {
  const kept = includedNow().filter((v) => v !== value);
  const next = (on ? [...kept, value] : kept).slice(-TWO);
  included.value = next;
  disambiguated.value = false;
  if (next.length === 1) setField(deviceField(), next[0]);
}

/**
 * Run the Refresh devices check, then re-read what the daemon serves so every backend's list follows the rescan.
 *
 * @returns {Promise<void>}
 */
export async function refreshDevices() {
  await runCheck("refresh");
  await refreshReadings().catch(() => undefined);
}

/**
 * Whether the NAA bring-up shows on the Device step: as the user left it, else open while the network backend lists
 * nothing.
 *
 * @returns {boolean}
 */
export const bringUpShown = () => bringUp.value ?? (fieldOf("backend") === NETWORK && listings().length === 0);

/** The page the NAA bring-up was opened from, which its Back returns to. */
const bringUpFrom = signal("device");

/**
 * Open the NAA bring-up where the Device step shows it, keeping the page it was opened from.
 *
 * @returns {void}
 */
export function openBringUp() {
  bringUpFrom.value = page.value;
  bringUp.value = true;
  show("device");
}

/**
 * Open the bring-up if it is shut, shut it if it is open; opened here, its Back returns to the Device step.
 *
 * @returns {void}
 */
export function toggleBringUp() {
  bringUpFrom.value = "device";
  bringUp.value = !bringUpShown();
}

/**
 * Leave the bring-up by its Back: it shuts, and the page it was opened from shows, the Device step where it opened by
 * itself.
 *
 * @returns {void}
 */
export function leaveBringUp() {
  const from = bringUp.value ? bringUpFrom.value : "device";
  bringUp.value = false;
  show(from);
}
