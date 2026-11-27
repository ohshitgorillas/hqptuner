// The Source header's options and the Display popover. The header line carries, after the hairline, an inline view
// switch for the page's Range and the spectrum's frequency span, and for the Meters pick, the Levels floor and the VU
// reference where the Source meter shows them, each writing its preference at once. The Display popover, parked to the
// left of its button on the header's end, holds how the page's meter draws, the spectrum's style and colors, the same
// options as rows with a line each, whether the spectrum shows its Range buttons, and the spectrum delay, a box taking
// the delay in seconds, written as the user leaves it.

import { html, TypedInput } from "../../../lib/dom.js";
import { FREQ_SPANS } from "../../../model/gauges/meter/meter.js";
import {
  METER_FLOORS,
  METER_RANGES,
  VU_REFERENCES,
  meterFloor,
  meters,
  pageRange,
  rangeButtons,
  setMeterFloor,
  setMeters,
  setPageRange,
  setRangeButtons,
  setSpectrumColors,
  setSpectrumStyle,
  setVuReference,
  spectrumColors,
  spectrumStyle,
  vuReference,
} from "../../../store/ui/prefs.js";
import { freqSpan, setFreqSpan } from "../../../store/faceplate/view.js";
import { sourceMeters } from "../../../store/faceplate/page/meter.js";
import { setSpectrumOffset, spectrumOffset } from "../../../store/meter/delay.js";
import { Seg } from "../drawers/pipelines/parts.js";
import { Popover, parkPanel, triggerProps } from "../Popover.js";

/** @typedef {import("../drawers/pipelines/parts.js").SegOption} Opt */
/** @typedef {{ target: { value: string } }} ChangeEv */

/** The popover's id, as its button names it. */
const DISPLAY = "display";

const LABEL = "Display";

/** @type {Opt[]} */
const SPECTRA = [
  { v: "trace", label: "Trace" },
  { v: "bars", label: "Bars" },
  { v: "ridges", label: "Ridges" },
  { v: "aurora", label: "Aurora" },
  { v: "fade", label: "Fade" },
  { v: "fire", label: "Flames" },
];

/** @type {Opt[]} */
const SUITES = [
  { v: "accent", label: "Accent" },
  { v: "retro", label: "Retro" },
  { v: "inferno", label: "Inferno" },
  { v: "viridis", label: "Viridis" },
  { v: "borealis", label: "Borealis" },
  { v: "mono", label: "Mono" },
];

/** @type {Opt[]} */
const FLOORS = METER_FLOORS.map((v) => ({ v, label: v }));

/** @type {Opt[]} */
const METERS = [
  { v: "levels", label: "Levels" },
  { v: "vu", label: "VU" },
];

/** @type {Opt[]} */
const VU_REFS = VU_REFERENCES.map((v) => ({ v, label: v }));

/** @type {Opt[]} */
const SHOW_HIDE = [
  { v: "1", label: "Show" },
  { v: "0", label: "Hide" },
];

/** @type {Opt[]} */
const RANGES = METER_RANGES.map((v) => ({ v, label: v }));

/** @type {Record<string, string>} */
const SPAN_LABELS = { full: "Full", half: "1/2", quarter: "1/4" };

/** @type {Opt[]} */
const SPANS = FREQ_SPANS.map((v) => ({ v, label: SPAN_LABELS[v] }));

/** @param {string} v */
const setShown = (v) => setRangeButtons(v === "1");

/** @typedef {import("../../../model/shell/place.js").Side} Side */
/** @typedef {import("../../../model/shell/place.js").Place} Place */

// Left of the button, its top level with the button's, kept 22 px off both plate edges; raised when it would come within
// 14 px of the plate's foot.
/** @type {{ side: Side, foot: number, at: Place }} */
const HOW = { side: 22, foot: 14, at: { x: "before", y: "top", gap: 8 } };

/** @param {HTMLElement} panel */
function parkBeside(panel) {
  parkPanel(panel, HOW);
}

/**
 * One field: its label (and unit) over its options, the one in force lit, and a line saying what it does; another
 * writes it.
 *
 * @param {{ label: string, unit?: string, man: string, opts: Opt[], value: string, set: (v: string) => void, testid?: string }} props
 */
function Field({ label, unit, man, opts, value, set, testid }) {
  return html`
    <div class="dfield" data-testid=${testid}>
      <span class="cl">${label}${unit && html` <span class="u">${unit}</span>`}</span>
      <${Seg} aria=${unit ? `${label}, ${unit}` : label} cls="view" value=${value} options=${opts} onChange=${set} />
      <p class="man">${man}</p>
    </div>
  `;
}

/**
 * The spectrum delay: its label over the delay in seconds, typed, and a line saying what it does; what the box holds
 * is written as the user leaves it.
 */
function Delay() {
  return html`
    <div class="dfield" data-field="vdelay">
      <span class="cl">Spectrum delay</span>
      <div class="num">
        <${TypedInput}
          type="number"
          class="vfd"
          min="-5"
          max="5"
          step="0.01"
          aria-label="Spectrum delay, seconds"
          value=${spectrumOffset.value}
          onChange=${(/** @type {ChangeEv} */ e) => setSpectrumOffset(e.target.value)}
        />
        <span class="u">s</span>
      </div>
      <p class="man">Adjust the spectrum's response to your own ears.</p>
    </div>
  `;
}

const Floor = () => html`
  <${Field} label="Levels floor" man="Change how far down the meter range goes." unit="dBFS" opts=${FLOORS} value=${meterFloor.value} set=${setMeterFloor} />
`;

const VuReference = () => html`
  <${Field} label="VU reference" man="Change the RMS level that reads 0 VU." unit="dBFS" opts=${VU_REFS} value=${vuReference.value} set=${setVuReference} />
`;

/**
 * The meter rows: the Meters pick where the Source meter offers one, then the row of each meter it shows, the Levels
 * floor before the VU reference.
 */
function MeterFields() {
  const shown = sourceMeters();
  return html`
    ${shown.pick && html`<${Field} label="Meters" man="Show level bars or VU meters beside the spectrum." opts=${METERS} value=${meters.value} set=${setMeters} />`}
    ${shown.levels && html`<${Floor} />`}
    ${shown.vu && html`<${VuReference} />`}
  `;
}

/**
 * One header switch: its engraved label, its unit where it has one, then the options, the one in force lit, another
 * writing it. Written as the spectrogram head's switches are (components/faceplate/drawers/source/Controls.js), on
 * one row and with no line saying what it does.
 *
 * @param {{ label: string, unit?: string, opts: Opt[], value: string, set: (v: string) => void, testid: string }} props
 */
function Switch({ label, unit, opts, value, set, testid }) {
  return html`
    <div class="mctl" data-testid=${testid}>
      <span class="eng">${label}</span>
      ${unit ? html`<span class="u">${unit}</span>` : null}
      <${Seg} aria=${unit ? `${label}, ${unit}` : label} cls="view" value=${value} options=${opts} onChange=${set} />
    </div>
  `;
}

/**
 * The Source header's switches, in order: Range, Frequency span, then the meter switches `sourceMeters()` shows, the
 * Meters pick before the Levels floor and the VU reference.
 */
export function SourceSwitches() {
  const shown = sourceMeters();
  return html`
    <${Switch} label="Range" unit="dB" opts=${RANGES} value=${pageRange.value} set=${setPageRange} testid="source-range" />
    <${Switch} label="Frequency span" opts=${SPANS} value=${freqSpan.value} set=${setFreqSpan} testid="source-span" />
    ${shown.pick && html`<${Switch} label="Meters" opts=${METERS} value=${meters.value} set=${setMeters} testid="source-meters" />`}
    ${shown.levels && html`<${Switch} label="Levels floor" unit="dBFS" opts=${FLOORS} value=${meterFloor.value} set=${setMeterFloor} testid="source-floor" />`}
    ${shown.vu && html`<${Switch} label="VU reference" unit="dBFS" opts=${VU_REFS} value=${vuReference.value} set=${setVuReference} testid="source-vu" />`}
  `;
}

/** The Display popover. */
export function DisplayOptions() {
  return html`
    <${Popover} id=${DISPLAY} cls="dpop" role="dialog" label=${LABEL} park=${parkBeside}>
      <${Field} label="Spectrum style" man="Change the spectrum's visual style." opts=${SPECTRA} value=${spectrumStyle.value} set=${setSpectrumStyle} />
      <${Field} label="Colors" man="Change the spectrum's colors." opts=${SUITES} value=${spectrumColors.value} set=${setSpectrumColors} />
      <${MeterFields} />
      <${Field}
        label="Range buttons"
        man="Show buttons on the spectrum to adjust the level range."
        opts=${SHOW_HIDE}
        value=${rangeButtons.value ? "1" : "0"}
        set=${setShown}
        testid="display-range-buttons"
      />
      <${Field} label="Range" unit="dB" man="Change how far down the spectrum's level range goes." opts=${RANGES} value=${pageRange.value} set=${setPageRange} testid="display-range" />
      <${Field} label="Frequency span" man="Show a limited range of the spectrum's frequency." opts=${SPANS} value=${freqSpan.value} set=${setFreqSpan} />
      <${Delay} />
    <//>
  `;
}

/** The Source header's button that opens the popover. */
export function DisplayButton() {
  return html`<button type="button" class="btn" ...${triggerProps(DISPLAY, "dialog")}>${LABEL}</button>`;
}
