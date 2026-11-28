// The Station builder's Hardware step: the wizard's questions (GPUs, E-cores, for two GPUs the card each job takes, for
// one its power), the engine attributes they resolve to (model/builders/station.js), and the result in the labels
// Settings' Hardware acceleration uses. The answers describe the machine, not the station: they land in the copy's
// Hardware answers, which Save writes into every station. Nothing here reaches the shared pending buffer.

import { html, TypedInput } from "../../../lib/dom.js";
import { hardwareAnswers } from "../../../model/builders/station.js";
import { committed } from "../../../model/store/bounds.js";
import { schema } from "../../../store/schema.js";
import { STATION_COPY } from "../../../store/faceplate/builders/station-data.js";
import { ask, asked, hardware, setHardwareAnswers } from "../../../store/faceplate/builders/station.js";
import { labelHead } from "../drawer/controls.js";
import { parts } from "./StationDevice.js";

/** The lines this step adds to the wizard's: its card labels, the owner's guidance for two cards and the machine's. // DRAFT */
export const HARDWARE_WORDS = {
  convolution: "Convolution card",
  resampling: "Resampling card",
  guidance: "depends on complexity of convolution and desired resampling filters",
  devices: "CUDA devices",
  machine:
    "These answers describe the machine, not this station. Save writes them to every station and restarts the engine once.",
};

/** One GPU's ratings, in the wizard's order. */
const POWER = ["none", "low", "high"];

/** The index bounds a card box commits inside, as Settings' CUDA devices box allows. */
const CARD_BOUNDS = { min: 0, max: 15, step: 1 };

/** The answer `key` holds, "" until asked. @param {string} key */
const held = (key) => asked.value[key] ?? "";

/**
 * Resolve the answers to the engine attributes and put them in the copy's Hardware answers, once the questions that
 * matter are answered: whether there is a GPU and, with one, either both cards or its rating.
 *
 * @returns {void}
 */
function resolve() {
  const gpu = held("gpu") === "yes";
  const cards =
    held("convolution") && held("resampling")
      ? { convolution: held("convolution"), resampling: held("resampling") }
      : null;
  if (held("gpu") === "" || (gpu && !cards && !held("power"))) return;
  setHardwareAnswers(
    hardwareAnswers({ gpu, ecores: held("ecores") === "yes", cards: gpu ? cards : null, power: held("power") }),
  );
}

/**
 * Answer question `key` and resolve.
 *
 * @param {string} key
 * @param {string} value
 * @returns {void}
 */
function answer(key, value) {
  ask(key, value);
  resolve();
}

/**
 * A box ticked for yes, unticked for no.
 *
 * @param {string} key
 * @param {string} label
 */
const tickBox = (key, label) => html`
  <label class="chk">
    <input
      type="checkbox"
      checked=${held(key) === "yes"}
      aria-label=${label}
      onChange=${(/** @type {{ currentTarget: { checked: boolean } }} */ e) => answer(key, e.currentTarget.checked ? "yes" : "no")}
    />
    ${label}
  </label>
`;

/**
 * A device index box: the typed number, committed inside the bounds.
 *
 * @param {string} key
 * @param {string} label
 */
const cardBox = (key, label) => html`
  <label class="ci">
    <span class="cl">${label}</span>
    <div class="num">
      <${TypedInput}
        type="number"
        class="vfd"
        aria-label=${label}
        value=${held(key)}
        min=${CARD_BOUNDS.min}
        max=${CARD_BOUNDS.max}
        step=${CARD_BOUNDS.step}
        onChange=${(/** @type {{ currentTarget: { value: string } }} */ e) => {
          const value = committed(e.currentTarget.value, CARD_BOUNDS);
          return value === null ? undefined : answer(key, value);
        }}
      />
    </div>
  </label>
`;

/**
 * One GPU's rating as a choice line.
 *
 * @param {string} label
 * @param {string} rating  the rating's id
 * @param {boolean} on
 */
const ratingLine = (label, rating, on) => html`
  <div class=${on ? "chline cur" : "chline"} data-v=${rating}>
    <div class="chl">
      <button type="button" class="radio" role="radio" aria-checked=${String(on)} aria-label=${label} onClick=${() => answer("power", rating)}></button>
      <span class="chn wide" onClick=${() => answer("power", rating)}><b>${label}</b></span>
    </div>
  </div>
`;

/**
 * An attribute's line in Settings' terms: its label, then its value's label in its options.
 *
 * @param {string} key
 */
function settingsLine(key) {
  const entry = schema[key];
  const value = hardware.value[key];
  const named = entry.options?.find((o) => String(o.value) === value)?.label ?? "";
  return html`<li data-k=${key} data-v=${value}>${entry.label}: ${named}</li>`;
}

/** The result in Settings' labels, once the answers have resolved; the CUDA devices after the three attributes for two cards. */
function Result() {
  const have = hardware.value;
  const devices = held("convolution") && held("resampling");
  return html`<ul class="stblock">
    ${["multicore", "ecores", "cuda"].map(settingsLine)}
    ${
      asked.value.gpu === "yes" && devices
        ? html`<li data-k="cudadevs" data-v=${`${have.cuda_dev},${have.cuda_cdev}`}>${HARDWARE_WORDS.devices}: DSP ${have.cuda_dev}, Convolution ${have.cuda_cdev}</li>`
        : null
    }
  </ul>`;
}

/** The Hardware step's rows. */
export function HardwareStep() {
  const gpu = held("gpu") === "yes";
  const two = held("convolution") && held("resampling");
  return html`
    <div class="drow drow-full" data-field="hardware">
      <p class="stinstr">${HARDWARE_WORDS.machine}</p>
      <div class="ctl">${labelHead(STATION_COPY.steps.hardware.title)} ${tickBox("gpu", STATION_COPY.hardware.has[0])} ${tickBox("ecores", STATION_COPY.hardware.has[1])}</div>
      ${
        gpu
          ? html`
              <p class="stinstr">${parts(STATION_COPY.hardware.two)}</p>
              <div class="cgrp">${cardBox("convolution", HARDWARE_WORDS.convolution)} ${cardBox("resampling", HARDWARE_WORDS.resampling)}</div>
              <p class="stinstr">${HARDWARE_WORDS.guidance}</p>
              ${
                two
                  ? null
                  : html`
                      <p class="stinstr">${STATION_COPY.hardware.power}</p>
                      <div class="chlist" role="radiogroup" aria-label=${STATION_COPY.hardware.power}>${STATION_COPY.hardware.powerAnswers.map((label, i) => ratingLine(label, POWER[i], held("power") === POWER[i]))}</div>
                    `
              }
            `
          : null
      }
      ${asked.value.gpu ? html`<${Result} />` : null}
    </div>
  `;
}
