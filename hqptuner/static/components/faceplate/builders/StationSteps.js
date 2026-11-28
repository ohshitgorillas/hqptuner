// The Station builder's step pages. A step page is its title row (the step's name, its count in the walk, the close), the
// wizard's question as its guide or the reason it skips, the step's rows (none while it skips), then Back and Next, each
// landing past the steps that skip. Rows come from one table keyed by step id; a step not built yet shows its guide
// and no rows.

import { html } from "../../../lib/dom.js";
import { OVERVIEW } from "../../../model/builders/builder.js";
import { STEP_IDS, backOf, nextOf } from "../../../model/builders/station.js";
import { STATION_COPY } from "../../../store/faceplate/builders/station-data.js";
import { facts, show, skipped } from "../../../store/faceplate/builders/station.js";
import { showBody } from "../../../store/faceplate/view.js";
import { parts } from "./StationDevice.js";

/** Each step's rows. @type {Record<string, () => unknown>} */
const ROWS = {};

/**
 * A page's title row in the section header grammar, its count after the name, the close at its end.
 *
 * @param {string} title
 * @param {string} count
 */
const titleRow = (title, count) => html`
  <div class="sh btitle">
    <span class="t">${title}</span>
    <span class="pbn">${count}</span>
    <span class="ln"></span>
    <button type="button" class="round dx" aria-label=${STATION_COPY.close} onClick=${() => showBody("chain")}>×</button>
  </div>
`;

/**
 * One step's page: title row, guide or skip line, rows, then Back and Next (Review where Next leaves the walk).
 *
 * @param {{ id: string }} props  id: the step shown
 * @returns {unknown}
 */
export function StepPage({ id }) {
  const st = STATION_COPY.steps[id];
  const why = skipped(id);
  const next = nextOf(id, facts());
  return html`
    <div class="pbstepp" data-step=${id}>
      ${titleRow(st.title, STATION_COPY.stepOf(STEP_IDS.indexOf(id) + 1, STEP_IDS.length))}
      <p class=${why ? "pbguide skip" : "pbguide"}>${why ? (st.skip ?? STATION_COPY.skipped) : parts(st.guide)}</p>
      <div class="pbsrows">${why ? null : ROWS[id]?.()}</div>
      <div class="pbnav">
        <span class="grow"></span>
        <button type="button" class="btn sm" onClick=${() => show(backOf(id, facts()))}>${STATION_COPY.back}</button>
        <button type="button" class="btn sm" onClick=${() => show(next)}>
          ${next === OVERVIEW ? STATION_COPY.review : STATION_COPY.next}
        </button>
      </div>
    </div>
  `;
}
