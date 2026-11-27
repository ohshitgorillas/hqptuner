// The Station builder's overview page: the title row with ×, the Station picker, the name window, the confirm line and
// the foot with the state line, Delete (offered only for a saved station other than the loaded one), Discard and Save.

import { html } from "../../../lib/dom.js";
import { NEW } from "../../../model/builders/builder.js";
import { ask, answerAsk, cancelAsk, refused } from "../../../store/faceplate/builders/shell.js";
import { STATION_COPY } from "../../../store/faceplate/builders/station-data.js";
import {
  askDelete,
  choices,
  deletable,
  discardCopy,
  pick,
  picked,
  save,
  setName,
  stateNow,
  stationError,
  typed,
} from "../../../store/faceplate/builders/station.js";
import { showBody } from "../../../store/faceplate/view.js";
import { restartMark } from "../drawer/controls.js";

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

/** The name window: it holds the Name typed, which opens as the station's name. */
function nameWindow() {
  return html`
    <label class="vfd bname">
      <span class="l">${STATION_COPY.name}</span>
      <input
        type="text"
        class="bnin"
        aria-label=${`${STATION_COPY.noun} ${STATION_COPY.name.toLowerCase()}`}
        value=${typed.value}
        maxlength="60"
        spellcheck="false"
        onInput=${(/** @type {Event} */ ev) => setName(/** @type {HTMLInputElement} */ (ev.currentTarget).value)}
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

/**
 * The foot: the state line, the restart mark in front of it while saving restarts the engine, and under it the refusal
 * for a missing name or the failure line; then Delete while the station picked can be deleted, Discard and Save as the
 * state says.
 */
function foot() {
  const s = stateNow();
  return html`
    <div class="pbfoot">
      <div class="pbstw">
        <div class=${s.pending ? "pbstate dirty" : "pbstate"}>
          ${s.line === "restarts" ? restartMark() : null}${STATION_COPY.state[s.line]}
        </div>
        <div class="pbcap">
          ${refused.value ? html`<span class="bref">${STATION_COPY.noName}</span>` : stationError.value}
        </div>
      </div>
      <span class="grow"></span>
      ${deletable() ? html`<button type="button" class="btn sm" onClick=${askDelete}>${STATION_COPY.remove}</button>` : null}
      <button type="button" class="btn sm" disabled=${s.discardOff} onClick=${discardCopy}>${STATION_COPY.discard}</button>
      <button type="button" class="btn sm" disabled=${s.saveOff} onClick=${() => void save()}>${STATION_COPY.save}</button>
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
