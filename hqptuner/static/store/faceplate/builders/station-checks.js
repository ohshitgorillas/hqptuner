// The Station builder's checks: each runs when it is tapped, whatever is playing, and is never refused or held. While a
// check runs its state names the running lines the wizard prints; when the answer lands it holds the verdict line, the
// answer and the server's readback; a refused call ends in a failure that says why. A check writes nothing into the
// builder's copy: each step decides what a verdict writes. No URL hash is read.

import { signal } from "@preact/signals";
import { api } from "../../../lib/api.js";
import { failText } from "../../../lib/errtext.js";
import { STATION_COPY } from "./station-data.js";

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

/** @typedef {"refresh" | "ipv6" | "usb" | "connection" | "dsd48"} Kind */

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
  dsd48: {
    call: api.checkDsd48,
    running: [STATION_COPY.connection.running],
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
 * Run check `kind` now: its state names the running lines, then holds the verdict or the failure. Whatever is playing,
 * and whether or not the check already runs, the route is called.
 *
 * @param {Kind} kind
 * @param {object} [body]  what the route is asked
 * @returns {Promise<void>}
 */
export async function runCheck(kind, body) {
  const { call, running, verdict } = CHECKS[kind];
  const tap = (taps[kind] = (taps[kind] ?? 0) + 1);
  hold(kind, { phase: "running", lines: running });
  try {
    const result = await call(body);
    if (taps[kind] !== tap) return;
    hold(kind, {
      phase: "done",
      lines: running,
      verdict: verdict(result.answer),
      answer: result.answer,
      readback: result.readback ?? result.restored ?? null,
    });
  } catch (caught) {
    if (taps[kind] === tap)
      hold(kind, { phase: "failed", lines: running, why: failText(STATION_COPY.checkFailed, caught) });
  }
}
