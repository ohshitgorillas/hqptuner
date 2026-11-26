// Shared /config form rows of the rendered mode-drawer suites (tests/js/components/faceplate-drawers/): each chain's
// 1x and Nx filter select, as the daemon's form carries them, and the values those selects show.

import { fieldReading } from "../readings.js";

/**
 * @typedef {object} ChainFilters
 * @property {string} pcm1x  the PCM chain's 1x filter value, shown by the `filter1x` field
 * @property {string} pcmnx  the PCM chain's Nx filter value, shown by the `filter` field
 * @property {string} sdm1x  the SDM chain's 1x filter value, shown by the `oversampling1x` field
 * @property {string} sdmnx  the SDM chain's Nx filter value, shown by the `oversampling` field
 */

/**
 * The form's four filter selects as served readings, PCM 1x and Nx then SDM 1x and Nx, each showing its value and
 * carrying `options` as its choices; `over` is each reading's own members (`show`, `restarts`, ...). `values` is keyed by
 * the served field name, for the caller's one `seedReadings` call.
 *
 * @param {ChainFilters} f
 * @param {{ value: string, label: string }[]} options
 * @param {Parameters<typeof fieldReading>[1]} [over]
 */
export const filterFields = ({ pcm1x, pcmnx, sdm1x, sdmnx }, options, over = {}) => ({
  values: Object.fromEntries(
    Object.entries({ filter1x: pcm1x, filter: pcmnx, oversampling1x: sdm1x, oversampling: sdmnx }).map(
      ([name, value]) => [name, fieldReading(value, { choices: options, ...over })],
    ),
  ),
});
