// The Station builder's Rates step: the drawer's rate dial given the builder's copy as its source, with the limits the
// Connection answer fixed as its hatch, then the station backend's DSD support and DSD rates rows with the manual's
// paragraphs, bound to the copy. Once the device's DSD rates are known the wizard's block of what the hardware supports
// shows, its 48kHz DSD line read from those rates. Nothing here reaches the shared pending buffer or the daemon.

import { html, TypedInput } from "../../../lib/dom.js";
import { truthy } from "../../../lib/coerce.js";
import { committed } from "../../../model/store/bounds.js";
import { field } from "../../../store/core/readings.js";
import { schema } from "../../../store/schema.js";
import { describe } from "../../../store/prose.js";
import { DSD_RATES, PCM_RATES } from "../../../store/schema/options.js";
import { RATE_LABEL } from "../../../store/ui/wirelabels.js";
import { dsdAt48k } from "../../../store/faceplate/builders/station-checks.js";
import { STATION_COPY } from "../../../store/faceplate/builders/station-data.js";
import { backendKey, fieldOf, limits, setField } from "../../../store/faceplate/builders/station.js";
import { rowOptions } from "../../../store/faceplate/drawer.js";
import { grayLine, labelHead, segButtons } from "../drawer/controls.js";
import { RateDial } from "../drawers/output/RateDial.js";

/** The words the block prints for its 48kHz DSD and SDM lines. */
export const BLOCK_WORDS = {
  yes: "yes",
  no: "no",
  nothing: "not announced",
  none: "None",
  dop: "via DoP",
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
 * The wizard's block of what the hardware supports, from the copy's answers and the 48 kHz DSD answer.
 *
 * @param {{ answer: "yes" | "no" | "nothing" }} props
 */
function Block({ answer }) {
  const sdm = tierLabel(DSD_RATES, "sdm_rate");
  const values = [
    tierLabel(PCM_RATES, "pcm_rate"),
    limits.value.sdm === 0 || !sdm
      ? BLOCK_WORDS.none
      : truthy(fieldOf(backendKey("dop")))
        ? `${sdm} (${BLOCK_WORDS.dop})`
        : sdm,
    BLOCK_WORDS[answer],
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

/** The Rates step's rows: the dial, the two DSD rows and, once the device's DSD rates are known, the block. */
export function RatesStep() {
  const answer = dsdAt48k();
  return html`
    <div class="drow drow-full stdial" data-field="rates">
      <div class="ctl"><${RateDial} label=${RATE_LABEL} source=${dialSource()} /></div>
    </div>
    ${copySegment("dsd-dop", backendKey("dop"))} ${copySegment("dsd-anydsd", backendKey("anydsd"))}
    ${answer ? html`<div class="drow drow-full" data-field="block"><${Block} answer=${answer} /></div>` : null}
  `;
}

/** The gray line PCM gain compensation gives while the copy holds no native DSD. */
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
      <div class="dact stknowns">${STATION_COPY.bits.values.map(knownBits)}</div>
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
