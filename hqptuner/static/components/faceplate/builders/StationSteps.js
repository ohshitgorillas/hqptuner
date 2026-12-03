// The Station builder's step pages. A step page is its title row (the step's name, its count in the walk, the close), the
// wizard's question as its guide, the step's rows, then Back and Next. Rows come from one table keyed by step id; a step
// not built yet shows its guide and no rows.

import { html } from "../../../lib/dom.js";
import { OVERVIEW } from "../../../model/builders/builder.js";
import { STEP_IDS, backOf, limitsOf, nextOf, volumeAnswers } from "../../../model/builders/station.js";
import { truthy } from "../../../lib/coerce.js";
import { schema } from "../../../store/schema.js";
import { ISO_LEVELS, MODES } from "../../../store/schema/options.js";
import { describe } from "../../../store/prose.js";
import { STATION_COPY } from "../../../store/faceplate/builders/station-data.js";
import {
  clearChecks,
  disambiguatedNow,
  facts,
  followDsdAt48k,
} from "../../../store/faceplate/builders/station-checks.js";
import {
  NETWORK,
  TIERS,
  ask,
  asked,
  backendKey,
  deviceField,
  fieldOf,
  heldLimits,
  included,
  openBringUp,
  railReading,
  setField,
  setLimits,
  setName,
  show,
  typed,
} from "../../../store/faceplate/builders/station.js";
import { showBody } from "../../../store/faceplate/view.js";
import { rowOptions } from "../../../store/faceplate/drawer.js";
import { labelHead, segButtons } from "../drawer/controls.js";
import { MoreNote, seeMore } from "../SeeMore.js";
import { CheckLines, ran } from "./StationChecks.js";
import { DeviceStep, choiceLine, choiceRow, parts } from "./StationDevice.js";
import { HardwareStep } from "./StationHardware.js";
import { RestartNotice } from "./StationOverview.js";
import { BitsStep, RatesStep } from "./StationRates.js";

/** The Name step's row: the name window over the copy's Name, beside the wizard's tips and its device line. */
const nameRow = () => html`
  <div class="drow" data-field="name">
    <div class="ctl">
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
    </div>
    <div class="man">
      <p>${parts(STATION_COPY.nameTips)}</p>
      <p>${parts(STATION_COPY.deviceLine, openBringUp)}</p>
    </div>
  </div>
`;

/** The backends a device reached directly runs on, as the daemon's form names them. */
const LOCAL = ["alsa", "coreaudio", "wasapi", "asio"];

/**
 * The Backend answer `backend` lights: the network answer for the network backend, the direct one for a local backend.
 *
 * @param {string} backend
 * @returns {string}
 */
const backendAnswer = (backend) => (backend === NETWORK ? NETWORK : LOCAL.includes(backend) ? "direct" : "");

/** The two backends a Windows daemon offers, the one I don't know chooses first. */
const WINDOWS = ["wasapi", "asio"];

/** The local backends the daemon's form lists, in its order. */
const locals = () =>
  rowOptions("backend")
    .map((o) => String(o.value))
    .filter((b) => LOCAL.includes(b));

/** Whether the direct answer asks which driver: the daemon's form lists both WASAPI and ASIO. */
const asksDriver = () => WINDOWS.every((b) => locals().includes(b));

/**
 * A Backend answer picked: the network answer writes the network backend, the direct one the local backend the daemon's
 * form lists, or asks which where it lists both WASAPI and ASIO. Nothing is sent to the daemon.
 *
 * @param {string} v
 * @returns {void}
 */
function pickBackend(v) {
  ask("backend", v);
  if (v === NETWORK) setField("backend", NETWORK);
  else if (!asksDriver()) setField("backend", locals()[0] ?? "");
}

/**
 * A driver answer picked: ASIO writes ASIO; WASAPI and I don't know write WASAPI. Nothing is sent to the daemon.
 *
 * @param {string} v
 * @returns {void}
 */
function pickDriver(v) {
  ask("driver", v);
  setField("backend", v === "asio" ? "asio" : "wasapi");
}

/** The driver question: WASAPI, ASIO and I don't know, the copy's driver lit, the owner's line under them. */
function driverRow() {
  const { question, answers, note } = STATION_COPY.driver;
  const held = fieldOf("backend");
  const cur = asked.value.driver ?? (WINDOWS.includes(held) ? held : "");
  const lines = Object.entries(answers).map(([v, label]) => ({ v, label }));
  return choiceRow({ id: "driver", label: question, lines, cur, man: note, pick: pickDriver });
}

/**
 * The Backend step's row: the wizard's two answers, each over the backends it covers, the copy's backend lit, and
 * under the direct answer the driver question where the daemon offers both WASAPI and ASIO.
 */
function backendRow() {
  const { label } = describe(schema.backend, "backend");
  const lit = asked.value.backend ?? backendAnswer(fieldOf("backend"));
  const lines = Object.entries(STATION_COPY.backends).map(([v, a]) => ({ v, ...a }));
  return html`
    <div class="drow drow-full pbchoice stchoice" data-field="backend">
      ${choiceRow({ id: "backend", label, lines, cur: lit, man: "", pick: (v) => (v === lit ? undefined : pickBackend(v)) })}
      ${lit === "direct" && asksDriver() ? driverRow() : null}
    </div>
  `;
}

/**
 * The USB listings check run on the two listings included, its device verdict written as the copy's device: the listing
 * that went. A failure verdict writes nothing. Once a verdict lands the walk passes the disambiguation page by.
 *
 * @returns {Promise<void>}
 */
const runUsb = () => {
  const [first, second] = included.value;
  return ran("usb", { backend: fieldOf("backend"), first, second }, (verdict) => {
    disambiguatedNow();
    if ("device" in verdict) setField(deviceField(), verdict.device);
  });
};

/** The disambiguation page's row: the wizard's instruction, its button, the check's lines and the device the copy holds. */
const usbRow = () => html`
  <div class="drow drow-full" data-field="usb">
    <p class="stinstr">${STATION_COPY.usb.instruction}</p>
    <div class="dact">
      <button type="button" class="btn xs" data-testid="usb-run" onClick=${runUsb}>${STATION_COPY.usb.button}</button>
    </div>
    <${CheckLines} kind="usb" />
    ${fieldOf(deviceField()) ? html`<p class="stdevice">${railReading("device")}</p>` : null}
  </div>
`;

/**
 * The Connection check run on the copy's device, the limits written from what it announced, none when it announced
 * nothing, and the copy's any-DSD from its 48 kHz DSD answer.
 *
 * @returns {Promise<void>}
 */
function runConnection() {
  const body = { backend: fieldOf("backend"), device: fieldOf(deviceField()) };
  return ran("connection", body, (caps) => {
    setLimits(limitsOf("usb", TIERS, caps, truthy(fieldOf(backendKey("dop")))));
    followDsdAt48k();
  });
}

/** The DoP value the copy's DSD support setting is on at. */
const DOP_ON = "1";

/**
 * A Connection answer picked: it only selects. Coax and Toslink fix the limits themselves, coax settling DSD64 via DoP
 * and so writing DoP on; USB or I2S takes them from the held announcement when it names the copy's device, with the
 * copy's any-DSD from its 48 kHz DSD answer, and fixes none otherwise. The check runs on its button.
 *
 * @param {string} v
 * @returns {void}
 */
function pickConnection(v) {
  clearChecks();
  ask("connection", v);
  setLimits(v === "usb" ? (heldLimits() ?? {}) : limitsOf(v, TIERS));
  if (v === "usb") followDsdAt48k();
  if (v === "coax") setField(backendKey("dop"), DOP_ON);
}

/** The Connection step's row: the wizard's three answers, and under USB or I2S the check's button and lines. */
function connectionRow() {
  const cur = asked.value.connection ?? "";
  const answers = /** @type {Record<string, string>} */ (STATION_COPY.connection.answers);
  const lines = Object.keys(answers).map((v) => ({ v, label: answers[v] }));
  return html`
    <div class="drow drow-full pbchoice stchoice" data-field="connection">
      <div class="ctl">${labelHead(STATION_COPY.steps.connection.title)}</div>
      <div class="chlist" role="radiogroup" aria-label=${STATION_COPY.steps.connection.title}>
        ${lines.map((l) => choiceLine(l, l.v === cur, pickConnection))}
      </div>
      ${
        cur === "usb"
          ? html`
              <div class="dact">
                <button type="button" class="btn xs" data-testid="connection-run" onClick=${runConnection}>
                  ${STATION_COPY.connection.check}
                </button>
              </div>
              <${CheckLines} kind="connection" />
            `
          : null
      }
    </div>
  `;
}

/**
 * One drawer row bound to the copy: the setting's label and its segment of options, the manual's paragraph beside it.
 *
 * @param {string} id  the row's id
 * @param {string} about  the setting's schema key, which its label and paragraph are read from
 * @param {{ options: { value: unknown, label: string }[], value: string, pick: (v: string) => unknown }} seg  the
 *   options, the one lit, and what a tap on another does
 */
function copyRow(id, about, seg) {
  const { label, tooltip } = describe(schema[about], about);
  return html`
    <div class="drow" data-field=${id}>
      <div class="ctl">${labelHead(label)} ${segButtons({ ...seg, label, off: false })}</div>
      <div class="man"><p>${tooltip}</p></div>
    </div>
  `;
}

/**
 * The row of an on-or-off setting in the copy, as the drawer draws it.
 *
 * @param {string} id  the row's id
 * @param {string} key  the setting, as the daemon's form names it
 */
const copySegment = (id, key) =>
  copyRow(id, key, {
    options: rowOptions(key),
    value: truthy(fieldOf(key)) ? "1" : "0",
    pick: (v) => setField(key, v),
  });

/** The Output mode step's row: the Output drawer's Output mode control over the copy's mode, PCM, SDM (DSD) and Auto. */
const modeRow = () =>
  copyRow("mode", "output_mode", { options: MODES, value: fieldOf("mode"), pick: (v) => setField("mode", v) });

/** Auto headroom's values as the file writes them: off, -3 dB, -6 dB. */
const LEVELS = ISO_LEVELS.map((o) => o.value);

/**
 * Write the settings a Volume answer fixes into the copy.
 *
 * @param {string} answer
 * @param {boolean} clipped
 * @returns {void}
 */
function writeVolume(answer, clipped) {
  for (const [key, value] of Object.entries(volumeAnswers(answer, clipped, LEVELS))) setField(key, value);
}

/**
 * Volume answered: Yes hands volume to the daemon's control; No fixes it with Auto headroom, at -3 dB until the
 * clipped-material question is answered.
 *
 * @param {string} v
 * @returns {void}
 */
function pickVolume(v) {
  ask("volume", v);
  ask("clipped", "");
  writeVolume(v, false);
}

/**
 * The clipped-material question answered: Auto headroom at -6 dB for yes, -3 dB for no.
 *
 * @param {string} v
 * @returns {void}
 */
function pickClipped(v) {
  ask("clipped", v);
  writeVolume("no", v === "yes");
}

/** The two hints under the clipped-material question: Hint 1 in place, Hint 2 with the rest of it behind see more. */
function hints() {
  const { hint1, hint2, hint2More } = STATION_COPY.volume;
  const name = /** @type {{ b: string }} */ (hint2[0]).b;
  return html`
    <p class="pbcap">${parts(hint1)}</p>
    <p class="pbcap">${parts(hint2)} ${seeMore("station-hint2")}</p>
    <${MoreNote} id="station-hint2" label=${name} paras=${/** @type {string[]} */ (/** @type {unknown} */ (hint2More.map((p) => parts(p))))} />
  `;
}

/** The Volume step's rows: the wizard's question with its warning, and on No the clipped question and the hints. */
function volumeRow() {
  const { volume } = STATION_COPY;
  const no = asked.value.volume === "no";
  const line = (/** @type {Record<string, string>} */ answers) =>
    Object.keys(answers).map((v) => ({ v, label: answers[v] }));
  return html`
    <div class="drow drow-full pbchoice stchoice" data-field="volume">
      ${choiceRow({
        id: "volume",
        label: STATION_COPY.steps.volume.title,
        lines: line(volume.answers),
        cur: asked.value.volume ?? "",
        pick: pickVolume,
        man: volume.warning,
      })}
      ${
        no
          ? [
              choiceRow({
                id: "clipped",
                label: volume.clipped,
                lines: line(volume.clippedAnswers),
                cur: asked.value.clipped ?? "",
                pick: pickClipped,
                man: "",
              }),
              hints(),
            ]
          : null
      }
    </div>
  `;
}

/** Each step's rows. @type {Record<string, () => unknown>} */
const ROWS = {
  name: nameRow,
  backend: backendRow,
  device: () => html`<${DeviceStep} />`,
  usb: usbRow,
  connection: () => [
    connectionRow(),
    copySegment("dsd-dop", backendKey("dop")),
    copySegment("dsd-anydsd", backendKey("anydsd")),
  ],
  mode: modeRow,
  rates: () => html`<${RatesStep} />`,
  bits: () => html`<${BitsStep} />`,
  volume: volumeRow,
  hardware: () => html`<${HardwareStep} />`,
};

/**
 * A page's title row in the section header grammar, its count after the name (none for a page outside the walk), the
 * close at its end.
 *
 * @param {string} title
 * @param {string} count
 */
const titleRow = (title, count) => html`
  <div class="sh btitle">
    <span class="t">${title}</span>
    ${count ? html`<span class="pbn">${count}</span>` : null}
    <span class="ln"></span>
    <button type="button" class="round dx" aria-label=${STATION_COPY.close} onClick=${() => showBody("chain")}>×</button>
  </div>
`;

/**
 * One page: title row, guide line and rows, then Back and Next (Review where Next leaves the walk). A step's title row
 * carries its count; the disambiguation page, outside the walk, carries none.
 *
 * @param {{ id: string }} props  id: the page shown
 * @returns {unknown}
 */
export function StepPage({ id }) {
  const st = STATION_COPY.steps[id];
  const next = nextOf(id, facts());
  const at = STEP_IDS.indexOf(id);
  return html`
    <div class="pbstepp" data-step=${id}>
      ${titleRow(st.title, at < 0 ? "" : STATION_COPY.stepOf(at + 1, STEP_IDS.length))}
      ${id === STEP_IDS[0] ? html`<${RestartNotice} />` : null}
      <p class="pbguide">${parts(st.guide)}</p>
      <div class="pbsrows">${ROWS[id]?.()}</div>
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
