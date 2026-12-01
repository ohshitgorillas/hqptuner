// The Station builder's step pages. A step page is its title row (the step's name, its count in the walk, the close), the
// wizard's question as its guide, the step's rows, then Back and Next. Rows come from one table keyed by step id; a step
// not built yet shows its guide and no rows.

import { html } from "../../../lib/dom.js";
import { OVERVIEW } from "../../../model/builders/builder.js";
import { STEP_IDS, backOf, limitsOf, nextOf, volumeAnswers } from "../../../model/builders/station.js";
import { truthy } from "../../../lib/coerce.js";
import { schema } from "../../../store/schema.js";
import { ISO_LEVELS } from "../../../store/schema/options.js";
import { describe } from "../../../store/prose.js";
import { STATION_COPY } from "../../../store/faceplate/builders/station-data.js";
import { clearChecks, disambiguatedNow, facts } from "../../../store/faceplate/builders/station-checks.js";
import {
  IPV4,
  IPV6,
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
import { labelHead } from "../drawer/controls.js";
import { MoreNote, seeMore } from "../SeeMore.js";
import { CheckLines, ran } from "./StationChecks.js";
import { DeviceStep, parts } from "./StationDevice.js";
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

/**
 * One answer as a choice line: its radio and the wizard's answer, a tap on either picks it.
 *
 * @param {{ v: string, label: string }} l
 * @param {boolean} on
 * @param {(v: string) => unknown} pick
 */
function choiceLine(l, on, pick) {
  const tap = () => pick(l.v);
  return html`
    <div class=${on ? "chline cur" : "chline"} data-v=${l.v}>
      <div class="chl">
        <button type="button" class="radio" role="radio" aria-checked=${String(on)} aria-label=${l.label} onClick=${tap}></button>
        <span class="chn wide" onClick=${tap}><b>${l.label}</b></span>
      </div>
    </div>
  `;
}

/**
 * A choice row: the setting's label over the answers, then the manual's paragraph beside them.
 *
 * @param {{ id: string, label: string, lines: { v: string, label: string }[], cur: string, pick: (v: string) => unknown,
 *   man: string }} c
 */
const choiceRow = ({ id, label, lines, cur, pick, man }) => html`
  <div class="ctl">${labelHead(label)}</div>
  <div class="chlist" role="radiogroup" aria-label=${label} data-ask=${id}>
    ${lines.map((l) => choiceLine(l, l.v === cur, pick))}
  </div>
  ${man ? html`<div class="man"><p>${man}</p></div>` : null}
`;

/** The Backend step's row: the wizard's answers the daemon offers, the copy's backend lit, the manual's paragraph. */
function backendRow() {
  const answers = /** @type {Record<string, string>} */ (STATION_COPY.backends);
  const lines = rowOptions("backend")
    .filter((o) => String(o.value) in answers)
    .map((o) => ({ v: String(o.value), label: answers[String(o.value)] }));
  const { label, tooltip } = describe(schema.backend, "backend");
  const lit = fieldOf("backend");
  return html`
    <div class="drow drow-full pbchoice stchoice" data-field="backend">
      ${choiceRow({ id: "backend", label, lines, cur: lit, man: tooltip, pick: (v) => (v === lit ? undefined : setField("backend", v)) })}
    </div>
  `;
}

/** The IPv6 answers' ids, in the wizard's order. */
const IPV6_ANSWERS = /** @type {const} */ (["yes", "no", "unknown"]);

/**
 * The IPv6 check run on the copy's NAA, its answer written as the copy's Discovery: IPv6 on only when the NAA stayed
 * listed.
 *
 * @returns {Promise<void>}
 */
const runIpv6 = () => ran("ipv6", { naa: fieldOf("net_device") }, (kept) => setField("net_ipv6", kept ? IPV6 : IPV4));

/**
 * An IPv6 answer picked: it only selects. No keeps IPv4; Yes and I don't know open the explanation with Start and Skip,
 * and the check runs on Start.
 *
 * @param {string} v
 * @returns {void}
 */
function pickIpv6(v) {
  clearChecks();
  ask("ipv6", v);
  if (v === "no") setField("net_ipv6", IPV4);
}

/** What "I don't know" shows: the wizard's explanation, Start and Skip. */
const detect = () => html`
  <div class="stdetect">
    <p>${STATION_COPY.ipv6.detect}</p>
    <p>${STATION_COPY.ipv6.skipHint}</p>
    <div class="dact">
      <button type="button" class="btn xs" data-testid="ipv6-start" onClick=${runIpv6}>${STATION_COPY.ipv6.start}</button>
      <button type="button" class="btn xs" data-testid="ipv6-skip" onClick=${() => pickIpv6("no")}>${STATION_COPY.ipv6.skip}</button>
    </div>
  </div>
`;

/** The IPv6 step's row: the wizard's three answers over the manual's Discovery paragraph, and the check's lines. */
function ipv6Row() {
  const { label, tooltip } = describe(schema.net_ipv6, "net_ipv6");
  const cur = asked.value.ipv6 ?? "";
  const lines = IPV6_ANSWERS.map((v) => ({ v, label: STATION_COPY.ipv6.answers[v] }));
  const yes = cur === "yes";
  return html`
    <div class="drow drow-full pbchoice stchoice" data-field="ipv6">
      ${choiceRow({ id: "ipv6", label, lines, cur, man: tooltip, pick: pickIpv6 })} ${yes || cur === "unknown" ? detect() : null}
      ${
        yes || cur === "unknown"
          ? html`<${CheckLines}
              kind="ipv6"
              lines=${yes ? [STATION_COPY.ipv6.yesRunning] : undefined}
              say=${yes ? (/** @type {unknown} */ kept) => (kept ? STATION_COPY.ipv6.yesGot : STATION_COPY.ipv6.yesFailed) : undefined}
            />`
          : null
      }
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
 * nothing.
 *
 * @returns {Promise<void>}
 */
function runConnection() {
  const body = { backend: fieldOf("backend"), device: fieldOf(deviceField()) };
  return ran("connection", body, (caps) => setLimits(limitsOf("usb", TIERS, caps, truthy(fieldOf(backendKey("dop"))))));
}

/**
 * A Connection answer picked: it only selects. Coax and Toslink fix the limits themselves; USB or I2S takes them from the
 * held announcement when it names the copy's device, and fixes none otherwise. The check runs on its button.
 *
 * @param {string} v
 * @returns {void}
 */
function pickConnection(v) {
  clearChecks();
  ask("connection", v);
  setLimits(v === "usb" ? (heldLimits() ?? {}) : limitsOf(v, TIERS));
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
  ipv6: ipv6Row,
  usb: usbRow,
  connection: connectionRow,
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
