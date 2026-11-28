// The Station builder's Rates step: the drawer's rate dial given the builder's copy as its source, with the limits the
// Connection answer fixed as its hatch, then the station backend's DSD support and DSD rates rows with the manual's
// paragraphs, bound to the copy. The 48k-family DSD check runs on its button and prints the wizard's block of what the
// hardware supports, its verdict as the block's 48kHz DSD line. Nothing here reaches the shared pending buffer.

import { html, TypedInput } from "../../../lib/dom.js";
import { truthy } from "../../../lib/coerce.js";
import { committed } from "../../../model/store/bounds.js";
import { field } from "../../../store/core/readings.js";
import { schema } from "../../../store/schema.js";
import { describe } from "../../../store/prose.js";
import { DSD_RATES, PCM_RATES } from "../../../store/schema/options.js";
import { RATE_LABEL } from "../../../store/ui/wirelabels.js";
import { checkOf } from "../../../store/faceplate/builders/station-checks.js";
import { STATION_COPY } from "../../../store/faceplate/builders/station-data.js";
import { backendKey, deviceField, fieldOf, limits, setField } from "../../../store/faceplate/builders/station.js";
import { rowOptions } from "../../../store/faceplate/drawer.js";
import { grayLine, labelHead, segButtons } from "../drawer/controls.js";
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

/** The gray line PCM gain compensation gives while the copy holds no native DSD. // DRAFT */
const GAIN_GRAY = "Only when native DSD is possible.";

/**
 * A number box bound to the copy: the copy's value in, a typed number committed inside the field's bounds out.
 *
 * @param {string} key  the setting, as the daemon's form names it
 * @param {string} label  the box's accessible name
 * @param {boolean} off  grayed and disabled
 */
function copyNumber(key, label, off) {
  const bounds = field(key).value.bounds;
  return html`
    <div class="num">
      <${TypedInput}
        type="number"
        class=${off ? "vfd grayed" : "vfd"}
        aria-label=${label}
        value=${fieldOf(key)}
        min=${bounds?.min}
        max=${bounds?.max}
        step=${bounds?.step}
        disabled=${off}
        onChange=${(/** @type {{ currentTarget: { value: string } }} */ e) => {
          const value = committed(e.currentTarget.value, bounds ?? null);
          return value === null ? undefined : setField(key, value);
        }}
      />
      ${schema[key].unit ? html`<span class="u">${schema[key].unit}</span>` : null}
    </div>
  `;
}

/** One of the manual's known DAC bits values: its line, one tap writing the number it ends on. @param {string} line */
const knownBits = (line) => html`
  <button type="button" class="btn xs stknown" onClick=${() => setField(backendKey("bits"), line.slice(line.lastIndexOf(" ") + 1))}>
    ${line}
  </button>
`;

/** The DAC bits · Gain step's rows: DAC bits with the manual's known values, then PCM gain compensation. */
export function BitsStep() {
  const bits = describe(schema[backendKey("bits")], backendKey("bits"));
  const gain = describe(schema.gain_comp, "gain_comp");
  const gated = truthy(fieldOf(backendKey("dop")));
  return html`
    <div class="drow" data-field="bits">
      <div class="ctl">${labelHead(bits.label)} ${copyNumber(backendKey("bits"), bits.label, false)}</div>
      <div class="man"><p>${bits.tooltip}</p></div>
    </div>
    <div class="drow drow-full" data-field="known">
      <p class="stinstr">${STATION_COPY.bits.known}</p>
      <div class="dact">${STATION_COPY.bits.values.map(knownBits)}</div>
    </div>
    <div class="drow" data-field="gain">
      <div class="ctl">
        ${labelHead(gain.label)} ${copyNumber("gain_comp", gain.label, gated)}
        ${grayLine(gated ? GAIN_GRAY : "", { drawer: "output", tab: "format" })}
      </div>
      <div class="man"><p>${gain.tooltip}</p></div>
    </div>
  `;
}
