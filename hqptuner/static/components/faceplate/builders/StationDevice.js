// The Station builder's Device step: the listings of the copy's backend in a glass well grouped by host, an include box
// each, and Refresh devices, then on an NAA station the IPv6 question as a row. Their paragraphs are the wizard's, drawn
// from the runs the copy module holds: plain text, bold, italic, code and links. The choice lines the steps share are
// here too.

import { html } from "../../../lib/dom.js";
import { schema } from "../../../store/schema.js";
import { describe } from "../../../store/prose.js";
import { STATION_COPY } from "../../../store/faceplate/builders/station-data.js";
import {
  bringUpShown,
  checkOf,
  clearChecks,
  include,
  leaveBringUp,
  refreshDevices,
  toggleBringUp,
  wellView,
} from "../../../store/faceplate/builders/station-checks.js";
import { IPV4, IPV6, NETWORK, ask, asked, fieldOf, setField } from "../../../store/faceplate/builders/station.js";
import { labelHead } from "../drawer/controls.js";
import { CheckLines, ran } from "./StationChecks.js";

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
 * Refresh devices and the lines the check prints.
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
    </div>
    ${state.phase === "failed" ? html`<p class="pbcap">${state.why}</p>` : null}
  `;
}

/** The NAA bring-up, the wizard's text whole, with its own Refresh devices and a Back to the page it was opened from. */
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
      <div class="dact">
        <button type="button" class="btn sm" data-testid="bring-up-back" onClick=${leaveBringUp}>${STATION_COPY.back}</button>
      </div>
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

/** @typedef {{ v: string, label: string, sub?: string }} Answer  an answer, and the second line under it if it has one */

/**
 * One answer as a choice line: its radio and the wizard's answer, any second line under it, a tap on either picks it.
 *
 * @param {Answer} l
 * @param {boolean} on
 * @param {(v: string) => unknown} pick
 */
export function choiceLine(l, on, pick) {
  const tap = () => pick(l.v);
  return html`
    <div class=${on ? "chline cur" : "chline"} data-v=${l.v}>
      <div class="chl">
        <button type="button" class="radio" role="radio" aria-checked=${String(on)} aria-label=${l.label} onClick=${tap}></button>
        <span class=${l.sub ? "chn wide two" : "chn wide"} onClick=${tap}>
          <b>${l.label}</b>${l.sub ? html`<span class="s">${l.sub}</span>` : null}
        </span>
      </div>
    </div>
  `;
}

/**
 * A choice row: the setting's label over the answers, then the manual's paragraph beside them.
 *
 * @param {{ id: string, label: string, lines: Answer[], cur: string, pick: (v: string) => unknown, man: string }} c
 */
export const choiceRow = ({ id, label, lines, cur, pick, man }) => html`
  <div class="ctl">${labelHead(label)}</div>
  <div class="chlist" role="radiogroup" aria-label=${label} data-ask=${id}>
    ${lines.map((l) => choiceLine(l, l.v === cur, pick))}
  </div>
  ${man ? html`<div class="man"><p>${man}</p></div>` : null}
`;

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
 * An IPv6 answer picked: it only selects. No keeps IPv4; Yes shows Start, I don't know the explanation with Start and
 * Skip, and the check runs on Start.
 *
 * @param {string} v
 * @returns {void}
 */
function pickIpv6(v) {
  clearChecks();
  ask("ipv6", v);
  if (v === "no") setField("net_ipv6", IPV4);
}

/** Start: the IPv6 check's button. */
const start = () => html`
  <button type="button" class="btn xs" data-testid="ipv6-start" onClick=${runIpv6}>${STATION_COPY.ipv6.start}</button>
`;

/** What "I don't know" shows: the wizard's explanation, Start and Skip. */
const detect = () => html`
  <div class="stdetect">
    <p>${STATION_COPY.ipv6.detect}</p>
    <p>${STATION_COPY.ipv6.skipHint}</p>
    <div class="dact">
      ${start()}
      <button type="button" class="btn xs" data-testid="ipv6-skip" onClick=${() => pickIpv6("no")}>${STATION_COPY.ipv6.skip}</button>
    </div>
  </div>
`;

/**
 * The IPv6 row an NAA station's Device page holds: the Discovery label over the wizard's three answers, its question
 * beside them in place of HQPlayer's doc sentence, then Start alone under Yes with Yes's own lines, or the explanation
 * with Start and Skip under I don't know, and the check's lines.
 */
function ipv6Row() {
  const { label } = describe(schema.net_ipv6, "net_ipv6");
  const cur = asked.value.ipv6 ?? "";
  const lines = IPV6_ANSWERS.map((v) => ({ v, label: STATION_COPY.ipv6.answers[v] }));
  const yes = cur === "yes";
  return html`
    <div class="drow drow-full pbchoice stchoice" data-field="ipv6">
      ${choiceRow({ id: "ipv6", label, lines, cur, man: STATION_COPY.ipv6.question, pick: pickIpv6 })}
      ${yes ? html`<div class="dact">${start()}</div>` : null} ${cur === "unknown" ? detect() : null}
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
 * The Device step's rows: the well and Refresh devices beside the wizard's paragraphs, the trigger under them, then the
 * IPv6 row on an NAA station. While the bring-up is open it takes the well's place, with its own Refresh devices, so the
 * page holds it whole.
 */
export function DeviceStep() {
  const open = bringUpShown();
  return html`
    <div class="drow drow-full" data-field="device">
      <div class="ctl">${labelHead(STATION_COPY.listings)} ${open ? null : [well(), refresh("refresh-devices")]}</div>
      ${open ? null : html`<div class="man">${STATION_COPY.deviceMore.map((p) => html`<p>${p}</p>`)}</div>`} ${naa()}
    </div>
    ${fieldOf("backend") === NETWORK ? ipv6Row() : null}
  `;
}
