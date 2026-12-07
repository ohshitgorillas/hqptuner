// Field binder — connects a control key to the three-tree store and renders the
// right primitive. The store contract (effective value, gray/disabled + reason,
// dirty highlight, tooltip, option source) lives HERE, once, instead of being
// copy-pasted into every control. A tab is then just a list of <Field k="..."/>.

import { signal } from "@preact/signals";
import { html } from "../../lib/dom.js";
import { schema } from "../../store/schema.js";
import { MATRIX_BYPASS_REASON } from "../../store/schema/gray.js";
import { effective, isDirty, httpFieldMap, formFieldName } from "../../store/resolve.js";
import { edit, setLive, autosave } from "../../store/actions.js";
import { refreshDevices } from "../../store/sync.js";
import { describe, selectedLabel } from "../../store/prose.js";
import { optionsFor, enumOptions, grayShapersByRate, stripRateSuffix } from "../../store/ui/options.js";
import { backendOptions } from "../../store/ui/backends.js";
import { grayRatesByDevice, grayModesByDevice } from "../../store/narrow/devicecaps.js";
import { narrowOptions, narrowCount, favOnlyModulators } from "../../store/narrow/match.js";
import { decorateOptions, plainClosedLabel, plainWidens } from "../../store/plainnames.js";
import { adviceNote, grayReason } from "../../store/ui/graying.js";
import { truthy } from "../../lib/coerce.js";
import { notesVisible, descVisible } from "../../store/ui/prefs.js";
import {
  widgetFor,
  tipsFor,
  favFor,
  badgeFor,
  starsFor,
  tierFor,
  collapseFor,
  FavoriteError,
  DescBlock,
} from "../binder.js";
import { Ask } from "../Ask.js";

/**
 * @typedef {import("../binder.js").FieldEntry} FieldEntry
 * @typedef {import("../binder.js").FieldMeta} FieldMeta
 * @typedef {import("../binder.js").FieldOptions} FieldOptions
 * @typedef {{ n: number, total: number }} NarrowBadge
 */

// http-lane number fields carry min/max/step parsed from the live GET /config
// form (the daemon is the authority for its own bounds). A schema entry may
// carry fallback min/max/step for fields whose form gives none (loudness
// steepness) — the form's value wins whenever it exists.
/**
 * @param {FieldEntry} entry
 * @param {"min" | "max" | "step"} name
 */
function cfgConstraint(entry, name) {
  if (entry.lane !== "http") return entry[name];
  const f = httpFieldMap(entry)[formFieldName(entry)];
  const v = f ? f[name] : undefined;
  return v == null ? entry[name] : v;
}

// Rescan-devices affordance for the output-device dropdowns (schema `rescan`).
// Sits in the field's grid column 2, directly under the device list.
const rescanning = signal(false);
// A rescan that could not put the live settings back reports that itself, into
// the bar the applies report through (store/sync.js).
async function doRescan() {
  rescanning.value = true;
  try {
    await refreshDevices();
  } finally {
    rescanning.value = false;
  }
}
// What a rescan costs: said under the device list while Setting descriptions is
// on, and on the Rescan button's hover while it is off. Only with auto-save on,
// because auto-save is what puts the live settings back afterwards
// (lanes/rescan.py) — with it off a rescan loses them and the sentence would be
// false. The matrix profile is the one exception either way: loading a profile
// needs live playback and the rescan has just stopped the engine, so nothing can
// pre-load it.
const RESCAN_COST = "Stops the engine. All live settings except matrix profiles survive.";
const rescanCostShown = () => autosave.value && notesVisible.value;

function RescanButton() {
  const title = autosave.value && !notesVisible.value ? RESCAN_COST : undefined;
  return html`<button
    type="button"
    class="rescan-btn"
    data-testid="rescan"
    title=${title}
    disabled=${rescanning.value}
    onClick=${doRescan}
  >
    ${rescanning.value ? "Rescanning…" : "⟳ Rescan devices"}
  </button>`;
}

// A boolean field's value reaches us in two shapes: the daemon's form parses a
// checkbox to a real `false`/`true`, while a staged edit is the string "1"/"0"
// the control wrote. A checkbox reads both through truthy() and never noticed.
// A segment does not — it matches its option values by string, so a `false`
// baseline matched neither "1" nor "0" and the switch rendered with NO active
// button at all. `bool` on the entry says "this control's value is a truth, not
// a token": normalize it to the pair the options are written in.
/**
 * @param {FieldEntry} entry
 * @param {string} key
 */
function controlValue(entry, key) {
  const v = effective(key);
  return entry.bool ? (truthy(v) ? "1" : "0") : v;
}

/**
 * The width and span opt-ins a schema entry asks for, as classes.
 *
 * Exported because the LIVE page renders the same entries through its own field
 * component, and a compact-less combobox is content-sized — its trigger changes
 * width as the selection changes (combobox.css).
 *
 * @param {FieldEntry} entry
 * @returns {string}
 */
export function widthClasses(entry) {
  const plain = entry.plainNames && plainWidens(entry.plainNames, () => (rawOptions(entry) || []).map((o) => o.label));
  return `${entry.wide ? "wide" : ""} ${entry.compact ? `compact compact-${entry.compact}` : ""} ${entry.span ? "span" : ""} ${plain ? "plain" : ""}`;
}

// Widget kind + the layout opt-ins + the dirty highlight, in that order.
/**
 * @param {FieldEntry} entry
 * @param {string} key
 * @param {string} label
 * @returns {string}
 */
function fieldClasses(entry, key, label) {
  return `field field-${entry.widget} ${label ? "" : "field-nolabel"} ${widthClasses(entry)} ${isDirty(key) ? "dirty" : ""}`;
}

// Option source: the schema's own list or the daemon form's, then the two
// client-side transforms — filter selects narrow their (large) option list by
// the active facets; shaper selects gray what the output rate can't reach.
// The field key threads into narrowOptions so a 1x dropdown reads its OWN
// apodizing state (per-chain, store/narrow/state.js).
/**
 * @param {FieldEntry} entry
 * @returns {FieldOptions}
 */
function rawOptions(entry) {
  if (entry.optionsFrom === "enum") return enumOptions(entry.enumKey || "");
  if (entry.optionsFrom === "backends") return backendOptions();
  if (entry.optionsFrom) return optionsFor(entry.optionsFrom, formFieldName(entry));
  return entry.options;
}
/**
 * @param {FieldEntry} entry
 * @param {string} key
 * @param {FieldOptions} raw
 * @returns {FieldOptions}
 */
function fieldOptions(entry, key, raw) {
  let options = raw;
  // The non-list widgets have no options at all, and none of the transforms
  // below has anything to do to them.
  if (!options) return undefined;
  if (entry.narrow) options = narrowOptions(options, entry.narrow, key);
  // The modulator dropdown's only narrowing: the favorites switch, against its
  // own stars, and only when it has some (store/narrow/match.js).
  if (entry.favKind === "modulators") options = favOnlyModulators(options);
  if (entry.rateGray) options = grayShapersByRate(options, entry.rateGray);
  // The rate suffix in a modulator's name is what the row's tier badge says, so
  // the row does not say it twice. Display only — `label` stays the raw name.
  if (entry.rateGray === "sdm") options = stripRateSuffix(options);
  // Last, because it is about the hardware rather than the settings: what the
  // selected output device announced it can carry (store/narrow/devicecaps.js).
  if (entry.deviceGray === "mode") options = grayModesByDevice(options);
  else if (entry.deviceGray) options = grayRatesByDevice(options, entry.deviceGray);
  // Decoration runs last of all: narrowing and graying join by raw label
  // (store/plainnames.js) and must never see the transform.
  if (entry.plainNames) options = decorateOptions(options, entry.plainNames);
  return options;
}

// Live result badge for a narrowable dropdown: "n/total" of how many options
// survive the active facets, counted off the RAW (pre-narrow) list. Always
// muted — accent on a control means staged edit, nothing else.
/**
 * @param {FieldEntry} entry
 * @param {string} key
 * @param {FieldOptions} raw
 * @returns {NarrowBadge | null}
 */
function narrowBadge(entry, key, raw) {
  if (!entry.narrow) return null;
  return raw ? narrowCount(raw, entry.narrow, key) : null;
}

// The label the closed control wears, read off the RAW list: narrowing can drop
// the current selection off the list the widget renders, and the control still
// has to name what is selected rather than fall back to the raw value.
/**
 * @param {FieldEntry} entry
 * @param {string} key
 * @param {FieldOptions} raw
 * @returns {string}
 */
function valueLabel(entry, key, raw) {
  const label = selectedLabel(raw, effective(key));
  return entry.plainNames ? plainClosedLabel(entry.plainNames, label) : label;
}

// A grayed control names WHY, visibly — the reason renders as a caption
// appended after the manual note (user decision; hover-only reasons
// proved undiscoverable) unless the schema suppresses it (quietGray).
// quietGray silences a reason whose cause is on the card itself ("Enable
// crossfeed to adjust" — the gate is one row up). The matrix-bypass reason is
// suppressed too, on every field: its card already carries BypassNote saying
// the same sentence once, so a per-field caption would repeat it under every
// control on the card. The reason still grays and still reaches the hover title.
const captionVisible = (/** @type {FieldEntry} */ entry, /** @type {string} */ reason) =>
  !!reason && !entry.quietGray && reason !== MATRIX_BYPASS_REASON;
// `inlineGray` moves that caption off the stack and into the control row, to
// the right of the widget itself, for short reasons on narrow controls where a
// line of its own under the manual note reads as unrelated prose.
const inlineCaption = (/** @type {FieldEntry} */ entry, /** @type {string} */ reason) =>
  captionVisible(entry, reason) && !!entry.inlineGray;
const stackedCaption = (/** @type {FieldEntry} */ entry, /** @type {string} */ reason) =>
  captionVisible(entry, reason) && !entry.inlineGray;

// Hover title. desc-carrying fields (filters, DSD sources) render the
// per-selection prose inline, so their hover always carries the OVERALL feature
// description; hoverNote fields never render an inline note, so hover is their
// only surface; other fields hover the tooltip only when the inline note is
// hidden (visible note + identical hover would be duplication).
//
// hoverNote fields (the rate pair): hover is their ONLY prose surface, so the
// tooltip outranks the gray reason. Elsewhere the reason takes the hover only
// when its visible caption is suppressed — a visible caption plus the same text
// on hover is duplication.
/**
 * @param {FieldEntry} entry
 * @param {FieldMeta} meta
 * @param {string} reason
 * @returns {string}
 */
function hoverTitle(entry, meta, reason) {
  const tip = entry.desc || entry.hoverNote || !notesVisible.value ? meta.tooltip : "";
  if (entry.hoverNote) return tip || reason;
  return captionVisible(entry, reason) ? tip : reason || tip;
}

// The prose under the control, in reading order: per-selection manual text,
// static feature note, gray reason, refused favorites write. The per-selection
// text is looked up in the RAW option list, not the narrowed one: a selection
// the facets narrowed off the menu still has prose, and it still describes what
// is selected.
/**
 * @param {FieldEntry} entry
 * @param {string} key
 * @param {FieldMeta} meta
 * @param {{ reason: string, options: FieldOptions }} state
 */
function fieldProse(entry, key, meta, { reason, options }) {
  const showDesc = entry.desc && descVisible.value;
  const showNote = !entry.desc && !entry.hoverNote && meta.tooltip && notesVisible.value;
  return html`
    ${showDesc ? html`<${DescBlock} entry=${entry} value=${effective(key)} options=${options} meta=${meta} />` : null}
    ${showNote ? html`<div class="field-note">${meta.tooltip}</div>` : null}
    ${entry.rescan && rescanCostShown() ? html`<div class="field-rescan-cost">${RESCAN_COST}</div>` : null}
    ${stackedCaption(entry, reason) ? html`<div class="field-gray-reason">${reason}</div>` : null}
    <${FavoriteError} entry=${entry} />
  `;
}

// Label row: the field name, optional sub-label, and the live narrow-result
// badge ("14/68", always muted).
/**
 * @param {{ entry: FieldEntry, label: string, badge: NarrowBadge | null }} props
 */
function FieldLabel({ entry, label, badge }) {
  return html`
    <label>
      ${label}${badge ? html`<span class="narrow-count">${badge.n}/${badge.total}</span>` : null}
      ${entry.sublabel ? html`<span class="label-alt">${entry.sublabel}</span>` : null}
    </label>
  `;
}

// The two captions that ride in the control row beside the widget: a gray
// reason placed inline by schema `inlineGray`, and an advisory note (`adviseWhen`)
// on a control that stays live.
/**
 * @param {{ entry: FieldEntry, reason: string, advice: string }} props
 */
function ControlCaptions({ entry, reason, advice }) {
  return html`
    ${inlineCaption(entry, reason) ? html`<span class="field-gray-reason">${reason}</span>` : null}
    ${advice ? html`<span class="field-advice">${advice}</span>` : null}
  `;
}

/**
 * Renders one settings row for schema key `k`: its label, the widget the schema
 * asks for wired to the store, and the prose and captions under it. Renders
 * nothing for a key the schema does not carry.
 * @param {{ k: string }} props
 */
export function Field({ k }) {
  const entry = /** @type {Record<string, FieldEntry>} */ (schema)[k];
  if (!entry) return null;
  const W = widgetFor(entry);
  const meta = describe(entry, k);
  // An explicit empty label means the row has NO name column: the card's own
  // head already names the thing the control switches, and a word repeating it
  // beside the switch is noise. Distinct from a missing label, which still falls
  // back to the manual's name for the control.
  const label = entry.label === "" ? "" : entry.label || meta.label;
  const reason = grayReason(k);
  // Advisory note (schema adviseWhen): always inline, never disables, never
  // touches the hover title — it is already visible beside the control.
  const advice = adviceNote(k);
  const raw = rawOptions(entry);
  const options = fieldOptions(entry, k, raw);
  const badge = narrowBadge(entry, k, raw);
  const { fav, onFav } = favFor(entry) || {};
  const classes = fieldClasses(entry, k, label);
  return html`
    <div class=${classes} data-k=${k} title=${hoverTitle(entry, meta, reason)}>
      ${label ? html`<${FieldLabel} entry=${entry} label=${label} badge=${badge} />` : null}
      <div class="control">
        <${W}
          value=${controlValue(entry, k)}
          options=${options}
          valueLabel=${valueLabel(entry, k, raw)}
          tips=${tipsFor(entry, meta)}
          fav=${fav}
          onFav=${onFav}
          badge=${badgeFor(entry)}
          stars=${starsFor(entry)}
          tier=${tierFor(entry)}
          collapse=${collapseFor(entry)}
          min=${cfgConstraint(entry, "min")}
          max=${cfgConstraint(entry, "max")}
          step=${cfgConstraint(entry, "step")}
          ticks=${entry.ticks}
          anchor=${entry.anchor}
          def=${entry.def}
          slider=${entry.slider}
          scale=${entry.scale}
          unit=${entry.unit}
          label=${label}
          disabled=${!!reason}
          onChange=${(/** @type {string | number} */ v) => edit(k, v)}
          onLive=${(/** @type {string | number} */ v) => setLive(k, v)}
          onCommit=${(/** @type {string | number} */ v) => edit(k, v)}
        />
        ${entry.unit && entry.widget !== "knob" ? html`<span class="unit">${entry.unit}</span>` : null}
        <${Ask} owner=${k} />
        <${ControlCaptions} entry=${entry} reason=${reason} advice=${advice} />
      </div>
      ${entry.rescan ? html`<${RescanButton} />` : null}
      ${fieldProse(entry, k, meta, { reason, options: raw })}
    </div>
  `;
}
