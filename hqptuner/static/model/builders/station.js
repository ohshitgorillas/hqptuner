// DOM-free decisions the Station builder's walk makes: the steps in their order, which of them do not apply to the
// station as the copy stands, and where Next and Back land past the ones that do not. Each takes its facts as an
// argument, returns a value and leaves its arguments as they were.

import { nextStep, prevStep } from "./builder.js";

/** The walk's step ids, in the spec's order. */
export const STEP_IDS = [
  "name",
  "backend",
  "device",
  "ipv6",
  "usb",
  "connection",
  "rates",
  "bits",
  "volume",
  "hardware",
];

/** The listings of one device that make the USB listings step apply. */
const TWO_LISTINGS = 2;

/** @typedef {{ network: boolean, listed: number }} Facts  whether the backend is the network one; how many listings are included */

/**
 * Whether step `id` does not apply: IPv6 off the network backend, USB listings unless two listings are included.
 *
 * @param {string} id
 * @param {Facts} facts
 * @returns {boolean}
 */
export function isSkipped(id, { network, listed }) {
  if (id === "ipv6") return !network;
  if (id === "usb") return listed !== TWO_LISTINGS;
  return false;
}

/**
 * The step Next lands on from `id`: the first later one that applies, else the overview.
 *
 * @param {string} id
 * @param {Facts} facts
 * @returns {string}
 */
export const nextOf = (id, facts) => nextStep(STEP_IDS, STEP_IDS.indexOf(id), (s) => isSkipped(s, facts));

/**
 * The step Back lands on from `id`: the nearest earlier one that applies, else the overview.
 *
 * @param {string} id
 * @param {Facts} facts
 * @returns {string}
 */
export const backOf = (id, facts) => prevStep(STEP_IDS, STEP_IDS.indexOf(id), (s) => isSkipped(s, facts));
