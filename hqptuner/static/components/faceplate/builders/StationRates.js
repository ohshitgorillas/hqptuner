// The Station builder's Rates step: the drawer's rate dial given the builder's copy as its source, with the limits the
// Connection answer fixed as its hatch, then the station backend's DSD support and DSD rates rows with the manual's
// paragraphs, bound to the copy. The 48k-family DSD check runs on its button and prints the wizard's block of what the
// hardware supports, its verdict as the block's 48kHz DSD line. Nothing here reaches the shared pending buffer.

import { html } from "../../../lib/dom.js";
import { truthy } from "../../../lib/coerce.js";
import { schema } from "../../../store/schema.js";
import { describe } from "../../../store/prose.js";
import { DSD_RATES, PCM_RATES } from "../../../store/schema/options.js";
import { RATE_LABEL } from "../../../store/ui/wirelabels.js";
import { checkOf } from "../../../store/faceplate/builders/station-checks.js";
import { STATION_COPY } from "../../../store/faceplate/builders/station-data.js";
import { backendKey, deviceField, fieldOf, limits, setField } from "../../../store/faceplate/builders/station.js";
import { rowOptions } from "../../../store/faceplate/drawer.js";
import { labelHead, segButtons } from "../drawer/controls.js";
import { RateDial } from "../drawers/output/RateDial.js";
import { CheckLines, ran } from "./StationChecks.js";

/** The words the block prints for its 48kHz DSD and SDM lines, and the check's button. // DRAFT */
export const BLOCK_WORDS = {
  yes: "yes",
  no: "no",
  nothing: "not announced",
  none: "None",
  dop: "via DoP",
  check: "Check 48kHz DSD",
};

/**
 * One drawer row bound to the copy: the setting's label and its segment of options, the manual's paragraph beside it.
 *
 * @param {string} id  the row's id
 * @param {string} key  the setting, as the daemon's form names it
 */
function copySegment(id, key) {
  const { label, tooltip } = describe(schema[key], key);
  const control = segButtons({
    options: rowOptions(key),
    value: truthy(fieldOf(key)) ? "1" : "0",
    label,
    off: false,
    pick: (v) => setField(key, v),
  });
  return html`
    <div class="drow" data-field=${id}>
      <div class="ctl">${labelHead(label)} ${control}</div>
      <div class="man"><p>${tooltip}</p></div>
    </div>
  `;
}

/** The rate dial's source: the copy's two limits, written back to the copy, hatched beyond what the Connection fixed. */
const dialSource = () => ({ read: fieldOf, write: setField, limits: limits.value });

/**
 * A rate setting's label in its menu, "" where the copy holds none.
 *
 * @param {{ value: string, label: string }[]} menu
 * @param {string} key
 * @returns {string}
 */
const tierLabel = (menu, key) => menu.find((o) => o.value === fieldOf(key))?.label ?? "";

/**
 * The 48k-family DSD check run on the copy's device, its answer written as the copy's DSD rates: a no takes the 48k
 * family out, a yes puts it in, and a device that announced nothing writes nothing.
 *
 * @returns {Promise<void>}
 */
function runDsd48() {
  const key = backendKey("anydsd");
  const [without, ...rest] = rowOptions(key);
  const body = { backend: fieldOf("backend"), device: fieldOf(deviceField()) };
  return ran("dsd48", body, (verdict) => {
    if (verdict === "no") setField(key, String(without.value));
    if (verdict === "yes") setField(key, String(rest[rest.length - 1].value));
  });
}

/** The block's 48kHz DSD value: the verdict as the check answered. */
const dsd48Word = () =>
  BLOCK_WORDS[/** @type {"yes" | "no" | "nothing"} */ (checkOf("dsd48").answer)] ?? BLOCK_WORDS.nothing;

/** The wizard's block of what the hardware supports, from the copy's answers and the check's verdict. */
function Block() {
  const sdm = tierLabel(DSD_RATES, "sdm_rate");
  const values = [
    tierLabel(PCM_RATES, "pcm_rate"),
    limits.value.sdm === 0 || !sdm
      ? BLOCK_WORDS.none
      : truthy(fieldOf(backendKey("dop")))
        ? `${sdm} (${BLOCK_WORDS.dop})`
        : sdm,
    dsd48Word(),
    fieldOf(backendKey("bits")),
    fieldOf("gain_comp"),
  ];
  return html`
    <ul class="stblock">
      ${STATION_COPY.rates.block.map((label, i) => html`<li>${label}: ${values[i]}</li>`)}
    </ul>
    <p class="pbcap">${STATION_COPY.rates.note}</p>
  `;
}

/** The Rates step's rows: the dial, the two DSD rows, the 48k-family check and, after its verdict, the block. */
export function RatesStep() {
  return html`
    <div class="drow drow-full" data-field="rates">
      <div class="ctl"><${RateDial} label=${RATE_LABEL} source=${dialSource()} /></div>
    </div>
    ${copySegment("dsd-dop", backendKey("dop"))} ${copySegment("dsd-anydsd", backendKey("anydsd"))}
    <div class="drow drow-full" data-field="dsd48">
      <div class="dact">
        <button type="button" class="btn xs" data-testid="dsd48-run" onClick=${runDsd48}>${BLOCK_WORDS.check}</button>
      </div>
      <${CheckLines} kind="dsd48" cost=${STATION_COPY.connection.cost} />
      ${checkOf("dsd48").phase === "done" ? html`<${Block} />` : null}
    </div>
  `;
}
