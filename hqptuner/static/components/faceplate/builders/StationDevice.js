// The Station builder's Device step and the NAA bring-up. Their paragraphs are the wizard's, drawn from the runs the copy
// module holds: plain text, bold, italic, code and links.

import { html } from "../../../lib/dom.js";

/** @typedef {import("../../../store/faceplate/builders/station-data.js").Part} Part */
/** @typedef {import("../../../store/faceplate/builders/station-data.js").Para} Para */

/**
 * One run of a paragraph.
 *
 * @param {Part} x
 * @returns {unknown}
 */
function run(x) {
  if (typeof x === "string") return x;
  if ("b" in x) return html`<b>${x.b}</b>`;
  if ("i" in x) return html`<i>${x.i}</i>`;
  if ("code" in x) return html`<code>${x.code}</code>`;
  if ("href" in x) return html`<a href=${x.href} target="_blank" rel="noopener noreferrer">${x.text}</a>`;
  return x.here;
}

/**
 * A paragraph's runs, or a plain string as it is.
 *
 * @param {string | Para} para
 * @returns {unknown}
 */
export const parts = (para) => (typeof para === "string" ? para : para.map(run));
