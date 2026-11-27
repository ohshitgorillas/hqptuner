// The Station builder's body: the rail and the page. The rail lists the overview, reading the shown station's name. The
// body opens on the loaded station.

import { useState } from "preact/hooks";
import { html } from "../../../lib/dom.js";
import { OVERVIEW } from "../../../model/builders/builder.js";
import { STATION_COPY } from "../../../store/faceplate/builders/station-data.js";
import { openStationBuilder } from "../../../store/faceplate/builders/station.js";
import { StationOverview, shownName } from "./StationOverview.js";

/** The rail: the overview, lit, reading the shown station's name. */
export function StationRail() {
  return html`
    <nav class="rail prail" aria-label=${STATION_COPY.title}>
      <button type="button" class="st open" data-stage=${OVERVIEW} aria-current="true">
        <span class="n">${STATION_COPY.overview}</span>
        <span class="v">${shownName() || STATION_COPY.newLabel}</span>
      </button>
    </nav>
  `;
}

/** Open on the loaded station, once per mount; runs during the first render. */
function openOnce() {
  void openStationBuilder();
  return true;
}

/** The Station builder's body: rail, hairline, page. */
export function StationBuilder() {
  useState(openOnce);
  return html`
    <div class="body" data-body="station">
      <${StationRail} />
      <div class="vrule"></div>
      <main class="page pbpage" aria-label=${STATION_COPY.noun}><${StationOverview} /></main>
    </div>
  `;
}
