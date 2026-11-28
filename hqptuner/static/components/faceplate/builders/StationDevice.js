// The Station builder's Device step and the NAA bring-up. Their paragraphs are the wizard's, drawn from the runs the copy
// module holds: plain text, bold, italic, code and links.

import { html } from "../../../lib/dom.js";

/** @typedef {import("../../../store/faceplate/builders/station-data.js").Part} Part */
/** @typedef {import("../../../store/faceplate/builders/station-data.js").Para} Para */

/**
 * One run of a paragraph; a `here` run is a link that calls `onHere`.
 *
 * @param {Part} x
 * @param {() => void} onHere
 * @returns {unknown}
 */
function run(x, onHere) {
  if (typeof x === "string") return x;
  if ("b" in x) return html`<b>${x.b}</b>`;
  if ("i" in x) return html`<i>${x.i}</i>`;
  if ("code" in x) return html`<code>${x.code}</code>`;
  if ("href" in x) return html`<a href=${x.href} target="_blank" rel="noopener noreferrer">${x.text}</a>`;
  return html`<button type="button" class="seemore" onClick=${onHere}>${x.here}</button>`;
}

/**
 * A paragraph's runs, or a plain string as it is.
 *
 * @param {string | Para} para
 * @param {() => void} [onHere]  what a `here` run does
 * @returns {unknown}
 */
export const parts = (para, onHere = () => {}) => (typeof para === "string" ? para : para.map((x) => run(x, onHere)));
