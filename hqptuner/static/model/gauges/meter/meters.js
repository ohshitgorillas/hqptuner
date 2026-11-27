// Which meters the page's Source levels column shows, free of the DOM: slim, the one the Meters pick names, and the
// pick itself offered; full, the level bars and the VU meters both, and no pick. The levels column draws what this
// returns, and the Source header offers the pick and the switches of the meters it returns while its one row holds
// them; where it does not they are the Display popover's.

/**
 * The Source meters shown: whether the Meters pick is offered, whether the level bars show, whether the VU meters show.
 *
 * @typedef {{ pick: boolean, levels: boolean, vu: boolean }} MetersShown
 */

/**
 * The Source meters shown on a slim or full section under the Meters pick `pick`.
 *
 * @param {boolean} slim
 * @param {string} pick  "levels" or "vu"
 * @returns {MetersShown}
 */
export function metersShown(slim, pick) {
  return { pick: slim, levels: !slim || pick === "levels", vu: !slim || pick === "vu" };
}

/** The plate width, CSS px, from which the Source header's one row holds the meter switches: the slim section's, the full's. */
const HEADER_HOLDS_FROM = { slim: 1268, full: 1356 };

/**
 * Whether the Source header's one row holds the meter switches, as a group, on a plate `width` CSS px wide: the title,
 * the hairline, Range, Frequency span, the meter switches and Display, each at its own size, fit the header, which is
 * the plate less the rail. One width serves both Meters picks, so the group does not change place under the pick.
 *
 * @param {boolean} slim
 * @param {number} width
 * @returns {boolean}
 */
export const headerHoldsMeters = (slim, width) => width >= HEADER_HOLDS_FROM[slim ? "slim" : "full"];
