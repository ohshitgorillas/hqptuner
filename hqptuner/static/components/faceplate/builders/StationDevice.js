// The Station builder's Device step: the listings of the copy's backend in a glass well grouped by host, an include box
// each, and Refresh devices with its cost. Their paragraphs are the wizard's, drawn from the runs the copy module holds:
// plain text, bold, italic, code and links.

import { html } from "../../../lib/dom.js";
import { STATION_COPY } from "../../../store/faceplate/builders/station-data.js";
import {
  bringUpShown,
  checkOf,
  include,
  refreshDevices,
  toggleBringUp,
  wellView,
} from "../../../store/faceplate/builders/station-checks.js";
import { labelHead } from "../drawer/controls.js";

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

/**
 * One listing in the well: its include box, its name and detail.
 *
 * @param {{ value: string, main: string, detail: string, on: boolean }} row
 */
const listing = (row) => html`
  <label class="dw" data-v=${row.value}>
    <input
      type="checkbox"
      checked=${row.on}
      aria-label=${row.main}
      onChange=${(/** @type {Event} */ ev) => include(row.value, /** @type {HTMLInputElement} */ (ev.currentTarget).checked)}
    />
    <span class="m">${row.main}</span>
    ${row.detail ? html`<span class="d">${row.detail}</span>` : null}
  </label>
`;

/** The well: the listings under their host's header, or a line saying there are none. */
function well() {
  const groups = wellView();
  return html`
    <div class="dwell" aria-label=${STATION_COPY.listings}>
      ${
        groups.length
          ? groups.map(
              (g) => html`
              <div class="gh"><span>${g.group}</span><span class="ln"></span></div>
              ${g.rows.map(listing)}
            `,
            )
          : html`<span class="d">${STATION_COPY.noListings}</span>`
      }
    </div>
  `;
}

/**
 * Refresh devices, its cost line beside it, and the lines the check prints.
 *
 * @param {string} id  the button's test id
 */
function refresh(id) {
  const state = checkOf("refresh");
  return html`
    <div class="dact">
      <button type="button" class="btn xs" data-testid=${id} onClick=${refreshDevices}>
        ${state.phase === "running" ? STATION_COPY.refreshing : STATION_COPY.refresh}
      </button>
      <span class="pbcap">${STATION_COPY.refreshCost}</span>
    </div>
    ${state.phase === "failed" ? html`<p class="pbcap">${state.why}</p>` : null}
  `;
}

/** The NAA bring-up, the wizard's text whole, with its own Refresh devices. */
function bringUpText() {
  const b = STATION_COPY.bringUp;
  return html`
    <div class="dbring">
      <p>${b.lead}</p>
      <ol>
        ${b.flavors.map((f) => html`<li>${parts(f)}</li>`)}
      </ol>
      <p>${parts(b.tip)}</p>
      <p>${b.refresh}</p>
      ${refresh("bring-up-refresh")}
      <h4 class="dcrit">${b.critical}</h4>
      <p>${parts(b.firewall)}</p>
      ${b.commands.map((c) => html`<p>${parts(c)}</p>`)}
      <p>${parts(b.fallback)}</p>
    </div>
  `;
}

/** The trigger that opens and closes the bring-up, and the bring-up under it while it is open. */
function naa() {
  const open = bringUpShown();
  return html`
    <div class="dnaa">
      <button type="button" class="seemore" data-testid="naa-bring-up" aria-expanded=${String(open)} onClick=${toggleBringUp}>
        ${STATION_COPY.naaTrigger}
      </button>
      ${open ? bringUpText() : null}
    </div>
  `;
}

/**
 * The Device step's row: the well and Refresh devices beside the wizard's paragraphs, the trigger under them. While the
 * bring-up is open it takes the well's place, with its own Refresh devices, so the page holds it whole.
 */
export function DeviceStep() {
  const open = bringUpShown();
  return html`
    <div class="drow drow-full" data-field="device">
      <div class="ctl">${labelHead(STATION_COPY.listings)} ${open ? null : [well(), refresh("refresh-devices")]}</div>
      ${open ? null : html`<div class="man">${STATION_COPY.deviceMore.map((p) => html`<p>${p}</p>`)}</div>`} ${naa()}
    </div>
  `;
}
