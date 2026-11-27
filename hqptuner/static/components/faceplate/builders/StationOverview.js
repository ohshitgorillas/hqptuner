// The Station builder's overview page: the title row with ×, the Station picker, the name window, the confirm line and
// the foot with Delete, offered only for a saved station other than the loaded one.

import { html } from "../../../lib/dom.js";
import { NEW } from "../../../model/builders/builder.js";
import { ask, answerAsk, cancelAsk } from "../../../store/faceplate/builders/shell.js";
import { STATION_COPY } from "../../../store/faceplate/builders/station-data.js";
import { askDelete, choices, deletable, pick, picked } from "../../../store/faceplate/builders/station.js";
import { showBody } from "../../../store/faceplate/view.js";

const SHUT = "×";

/** The name the station picked goes by: its own, none for New station. */
export const shownName = () => (picked.value === NEW ? "" : picked.value);

/** The title row: the builder's name and its ×. */
function titleRow() {
  return html`
    <div class="sh btitle">
      <span class="t">${STATION_COPY.title}</span>
      <span class="ln"></span>
      <button type="button" class="round dx" aria-label=${STATION_COPY.close} onClick=${() => showBody("chain")}>
        ${SHUT}
      </button>
    </div>
  `;
}

/** The picker: every saved station, then New station. */
function picker() {
  return html`
    <label class="vfd pbpick">
      <span class="l">${STATION_COPY.noun}</span>
      <select
        aria-label=${STATION_COPY.noun}
        value=${picked.value}
        onChange=${(/** @type {Event} */ ev) => void pick(/** @type {HTMLSelectElement} */ (ev.currentTarget).value)}
      >
        ${choices().map((c) => html`<option key=${c} value=${c}>${c === NEW ? STATION_COPY.newLabel : c}</option>`)}
      </select>
    </label>
  `;
}

/** The name window, read only: it shows the station's name. */
function nameWindow() {
  return html`
    <label class="vfd bname">
      <span class="l">${STATION_COPY.name}</span>
      <input
        type="text"
        class="bnin"
        aria-label=${`${STATION_COPY.noun} ${STATION_COPY.name.toLowerCase()}`}
        value=${shownName()}
        readonly
        spellcheck="false"
      />
    </label>
  `;
}

/** The confirm line: the question asked, Confirm, Cancel; nothing while none is asked. */
function askLine() {
  const q = ask.value;
  if (!q) return null;
  return html`
    <div class="bask" role="alert">
      <span>${q.text}</span>
      <button type="button" class="btn sm" onClick=${answerAsk}>${STATION_COPY.confirm}</button>
      <button type="button" class="btn sm" onClick=${cancelAsk}>${STATION_COPY.cancel}</button>
    </div>
  `;
}

/** The foot: Delete while the station picked can be deleted. */
function foot() {
  return html`
    <div class="pbfoot">
      <span class="grow"></span>
      ${deletable() ? html`<button type="button" class="btn sm" onClick=${askDelete}>${STATION_COPY.remove}</button>` : null}
    </div>
  `;
}

/** The overview: the title row, then which station and its name, the confirm line and the foot. */
export function StationOverview() {
  return html`
    <div class="pbov">
      ${titleRow()}
      <div class="pbsavebox">
        <div class="pbid">${picker()} ${nameWindow()}</div>
        <div class="pbask">${askLine()}</div>
        ${foot()}
      </div>
    </div>
  `;
}
