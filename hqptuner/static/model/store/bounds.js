/** @typedef {import("./reading.js").Bounds} Bounds */

/**
 * What a number box commits for what was typed: the typed text where it lies inside the bounds, or where the field has
 * none; the nearest bound, as text, where it lies outside; nothing for a blank or non-numeric box.
 *
 * @param {string} typed
 * @param {Bounds} bounds
 * @returns {string | null}
 */
export function committed(typed, bounds) {
  const number = typed.trim() === "" ? NaN : Number(typed);
  if (!Number.isFinite(number)) return null;
  if (bounds === null) return typed;
  if (number > bounds.max) return String(bounds.max);
  if (number < bounds.min) return String(bounds.min);
  return typed;
}
