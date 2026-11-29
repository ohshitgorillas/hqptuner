// The Station builder's body: the rail and the page. The rail lists the overview, then the ten steps, each reading its
// answer, Skipped where it does not apply. The page is the overview or a step's page. The body opens on the loaded
// station.

import { useState } from "preact/hooks";
import { html } from "../../../lib/dom.js";
import { OVERVIEW } from "../../../model/builders/builder.js";
import { STEP_IDS } from "../../../model/builders/station.js";
import { STATION_COPY } from "../../../store/faceplate/builders/station-data.js";
import { openStationBuilder, page, railReading, show, skipped } from "../../../store/faceplate/builders/station.js";
import { StationOverview, shownName } from "./StationOverview.js";
import { StepPage } from "./StationSteps.js";

/**
 * One rail entry: its title and reading, lit while its page shows.
 *
 * @param {{ id: string, title: string, value: string }} props
 */
function Entry({ id, title, value }) {
  const cls = ["st", id === page.value ? "open" : "", id !== OVERVIEW && skipped(id) ? "skip" : ""];
  return html`
    <button
      type="button"
      class=${cls.filter(Boolean).join(" ")}
      data-stage=${id}
      aria-current=${String(id === page.value)}
      onClick=${() => show(id)}
    >
      <span class="n">${title}</span>
      <span class="v">${value}</span>
    </button>
  `;
}

/** The rail: the overview reading the shown station's name, then each step reading its answer. */
export function StationRail() {
  return html`
    <nav class="rail prail strail" aria-label=${STATION_COPY.title}>
      <${Entry} id=${OVERVIEW} title=${STATION_COPY.overview} value=${shownName() || STATION_COPY.newLabel} />
      ${STEP_IDS.map(
        (id) => html`<${Entry} key=${id} id=${id} title=${STATION_COPY.steps[id].title} value=${railReading(id)} />`,
      )}
    </nav>
  `;
}

/** Open on the loaded station, once per mount; runs during the first render. */
function openOnce() {
  void openStationBuilder();
  return true;
}

/** The page showing: the overview, or a step's page. */
export function StationPage() {
  const at = page.value;
  return at === OVERVIEW ? html`<${StationOverview} />` : html`<${StepPage} id=${at} />`;
}

/** The Station builder's body: rail, hairline, page. */
export function StationBuilder() {
  useState(openOnce);
  return html`
    <div class="body" data-body="station">
      <${StationRail} />
      <div class="vrule"></div>
      <main class="page pbpage" aria-label=${STATION_COPY.noun}><${StationPage} /></main>
    </div>
  `;
}
