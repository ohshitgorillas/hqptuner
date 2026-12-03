// The Station builder's overview page: the title row with ×, and the restart line of a new station while the engine
// plays; the owner's greeting and what the station holds beside the chain picture with the station's part lit; Matrix
// profiles with the HQPTuner Tips line beside it; the Station picker, the name window, the confirm line and the foot
// with the state line, Start from scratch, Change something, Delete (offered only for a saved station other than the
// loaded one), Discard and Save.

import { html } from "../../../lib/dom.js";
import { NEW } from "../../../model/builders/builder.js";
import { STEP_IDS } from "../../../model/builders/station.js";
import { ask, answerAsk, cancelAsk, refused } from "../../../store/faceplate/builders/shell.js";
import { STATION_COPY } from "../../../store/faceplate/builders/station-data.js";
import {
  askDelete,
  choices,
  deletable,
  discardCopy,
  pick,
  picked,
  railReading,
  save,
  setName,
  show,
  stateNow,
  stationError,
  typed,
} from "../../../store/faceplate/builders/station.js";
import { railNow, railStages } from "../../../store/faceplate/chain.js";
import { enginePlaying } from "../../../store/signals.js";
import { showBody } from "../../../store/faceplate/view.js";
import { restartMark } from "../drawer/controls.js";
import { parts } from "./StationDevice.js";

const SHUT = "×";
const GO = "›";

/** The rail stages the station owns: the volume and the output device. */
const STATION_STAGES = ["volume", "output"];

/** The name the station picked goes by: its own, none for New station. */
export const shownName = () => (picked.value === NEW ? "" : picked.value);

/** The title row: the builder's name, the restart line where it applies, and its ×. */
function titleRow() {
  return html`
    <div class="sh btitle">
      <span class="t">${STATION_COPY.title}</span>
      <${RestartNotice} />
      <span class="ln"></span>
      <button type="button" class="round dx" aria-label=${STATION_COPY.close} onClick=${() => showBody("chain")}>
        ${SHUT}
      </button>
    </div>
  `;
}

/**
 * The one line a new station says up front while the engine plays: building it restarts the engine. A line only; it
 * disables nothing and holds nothing back.
 */
export function RestartNotice() {
  return picked.value === NEW && enginePlaying.value
    ? html`<p class="pbcap" data-testid="restart-notice">${STATION_COPY.restartNotice}</p>`
    : null;
}

/** Start from scratch: open New station, the running config with no answers written, at the first step. */
async function scratch() {
  await pick(NEW);
  show(STEP_IDS[0]);
}

/**
 * One line of what the station holds: its title, its reading, › to where it is set.
 *
 * @param {string} cls
 * @param {string} title
 * @param {string} value
 * @param {() => void} onClick
 */
function holdRow(cls, title, value, onClick) {
  return html`
    <button type="button" class=${cls} onClick=${onClick}>
      <b>${title}</b>
      <span class="pa" title=${value}>${value}</span>
      <span class="pgo" aria-hidden="true">${GO}</span>
    </button>
  `;
}

/**
 * The holds: one row per step with its reading, in two columns so the page fits, then Matrix profiles opening the
 * Profile builder with the HQPTuner Tips line beside it.
 */
function holds() {
  return html`
    <div class="pbholds">
      <div class="pbhh">${STATION_COPY.holds}</div>
      <div class="strows">
        ${STEP_IDS.map((id) => holdRow("pbhold", STATION_COPY.steps[id].title, railReading(id), () => show(id)))}
      </div>
      <div class="stmx">
        ${holdRow("pbhold pbpl", STATION_COPY.matrix, "", () => showBody("profile"))}
        <p class="sttip">${parts(STATION_COPY.nameTips)}</p>
      </div>
    </div>
  `;
}

/**
 * A rail stage's classes in the chain picture: lit where the station owns it, indented under its parent stage.
 *
 * @param {{ id: string, level: number }} s
 * @returns {string}
 */
const stageClass = (s) => [STATION_STAGES.includes(s.id) ? "mx" : "", s.level ? "sub" : ""].join(" ").trim();

/** The chain picture: every rail stage named, the station's part lit. */
const chainPicture = () => html`
  <ol class="pbchain">
    ${railStages(railNow()).map(
      (s) => html`
        <li key=${s.id} class=${stageClass(s)}>
          <span class="d"></span>
          <span>${s.name}</span>
        </li>
      `,
    )}
  </ol>
`;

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
      <button type="button" class="btn sm" onClick=${() => void scratch()}>${STATION_COPY.scratch}</button>
      <button type="button" class="btn sm" onClick=${() => show(STEP_IDS[0])}>${STATION_COPY.change}</button>
      ${deletable() ? html`<button type="button" class="btn sm" onClick=${askDelete}>${STATION_COPY.remove}</button>` : null}
      <button type="button" class="btn sm" disabled=${s.discardOff} onClick=${discardCopy}>${STATION_COPY.discard}</button>
      <button type="button" class="btn sm" disabled=${s.saveOff} onClick=${() => void save()}>${STATION_COPY.save}</button>
    </div>
  `;
}

/**
 * The overview: the title row, the greeting and the holds beside the chain picture, Matrix profiles with the Tips line
 * across the page under them, then which station and its name, the confirm line and the foot.
 */
export function StationOverview() {
  return html`
    <div class="pbov stov">
      ${titleRow()}
      <div class="pbovtop">
        <div class="pbovl">
          <div class="stgreet">${STATION_COPY.greeting.map((p) => html`<p class="pbintro">${p}</p>`)}</div>
          ${holds()}
        </div>
        ${chainPicture()}
      </div>
      <div class="pbsavebox">
        <div class="pbid">${picker()} ${nameWindow()}</div>
        <div class="pbask">${askLine()}</div>
        ${foot()}
      </div>
    </div>
  `;
}
