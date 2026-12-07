// Simplified option names for the dropdowns that carry an overlay: the six
// chain controls (filters, dither, modulator) and the two DSD source controls
// (integrator, SDM to SDM conversion). The plain-names overlay
// (/api/metadata `plain_names`) annotates
// raw engine names with a family / variant / leaf / short breakdown; when the
// "Option style" pref is Simplified, the dropdowns render the leaf text grouped
// under family and variant headers, in the overlay's own curated order. An
// overlay whose entries carry no family is flat: the same leaf and short text,
// rendered as one ungrouped list in the overlay's order. The
// option `label` stays the raw engine name in both modes — narrowing, favorites,
// facet tips and rate graying all join by label and never see this transform.
// A name the overlay does not know renders raw and sorts after every known
// group; the engine stays the enumeration authority (architecture §2).
import { metadata } from "./signals.js";
import { plainNames } from "./ui/prefs.js";

/**
 * @typedef {{ family?: string, variant?: string | null, leaf: string, short: string,
 *   rec?: boolean }} PlainEntry
 *   A flat overlay's entries carry the two display fields alone — no family, so
 *   no grouping — and the renderer puts such a row at the top level.
 * @typedef {{ entries: Record<string, PlainEntry>, families: Record<string, string>,
 *   variants: Record<string, string> }} PlainOverlay
 *   One kind's overlay: per-name entries plus the family and family|variant
 *   blurb maps rendered as header captions.
 */

// Simplified display drops the trailing two-stage clause the overlay's own
// `leaf` and `short` carry. The two-stage filters are the only ones Simplified
// mode offers on the SDM chain — their single-stage twins are hidden there
// (store/ui/options.js) and the PCM chain enumerates no `-2s` at all — so the
// clause names a distinction no Simplified list can show. It is a display strip
// and nothing more: the overlay data keeps every word, Standard mode keeps the
// raw engine name, and the description prose keeps its two-stage notes.
const TWO_STAGE_CLAUSE = /, (?:two-stage|2-stage)$/;
/**
 * One overlay display string as Simplified mode renders it.
 * @param {string} text the overlay's own `leaf` or `short`
 * @returns {string}
 */
const simplified = (text) => text.replace(TWO_STAGE_CLAUSE, "");

// A daemon label can be any string, so a table keyed by one answers its own keys only: "constructor" and "__proto__"
// are unknown labels, not the members every object inherits.
/**
 * @template T
 * @param {Record<string, T>} table
 * @param {string} key
 * @returns {T | undefined}
 */
const own = (table, key) => (Object.hasOwn(table, key) ? table[key] : undefined);

// Overlays that name only some of the engine's options: the HF filter overlay
// words four HQPlayer 6.3 names and leaves the rest raw. Their lists keep the
// engine's own order in Simplified, and their field widens only while the
// engine lists a name the overlay knows.
const PARTIAL = new Set(["junk_filter"]);

/**
 * @param {string} kind the overlay section: an entry's `plainNames` value
 * @returns {PlainOverlay | null}
 */
function db(kind) {
  const pn = metadata.value && metadata.value.plain_names;
  return (pn && pn[kind]) || null;
}

// One name's overlay row, for a caller that wants the breakdown rather than a
// decorated option list. Deliberately NOT behind the "Option style" pref, unlike
// everything else here: the pref chooses which of the two names a DROPDOWN
// shows, and a caller showing both at once has no such choice to honor.
/**
 * One name's overlay entry, null when the overlay does not carry it.
 *
 * @param {string} kind the overlay section: an entry's `plainNames` value
 * @param {string} name the raw engine name
 * @returns {PlainEntry | null}
 */
export function plainEntry(kind, name) {
  const overlay = db(kind);
  return (overlay && own(overlay.entries, name)) || null;
}

// Curated order = first appearance in the overlay: families rank by the first
// entry naming them, variants by the first entry naming that family+variant
// pair (a null variant ranks the same way, as its family's bare rows), and
// every entry ranks by its own position, ordering the rows inside one group.
/**
 * @param {Record<string, PlainEntry>} entries
 * @returns {{ family: Map<string, number>, variant: Map<string, number>, entry: Map<string, number> }}
 */
function ranks(entries) {
  /** @type {Map<string, number>} */
  const family = new Map();
  /** @type {Map<string, number>} */
  const variant = new Map();
  /** @type {Map<string, number>} */
  const entry = new Map();
  Object.entries(entries).forEach(([name, e], i) => {
    entry.set(name, i);
    // A flat overlay's entries carry no family at all, so there is no group to
    // rank them into — their own position is the whole ordering.
    if (e.family == null) return;
    if (!family.has(e.family)) family.set(e.family, i);
    const vk = `${e.family}\0${e.variant || ""}`;
    if (!variant.has(vk)) variant.set(vk, i);
  });
  return { family, variant, entry };
}

/**
 * Decorate and reorder one dropdown's options for Simplified display: known
 * options gain `display` (leaf), `closedLabel` (short), `group` (family),
 * `subgroup` (variant) and the group's header captions (`groupBlurb`,
 * `subgroupBlurb`, absent when the overlay has none), and sort by family then
 * variant first-appearance in the overlay, then the overlay's own entry order
 * within a group; unknown options stay raw and sort
 * last in input order. An option whose entry carries no family gains the two
 * display fields alone and sorts by the overlay's entry order. A partial
 * overlay decorates the same way and keeps the input order. Identity — the
 * same array, untouched — when the pref is Standard or the overlay is missing.
 * @template {{ label: string }} T
 * @param {T[]} options
 * @param {string} kind the overlay section: an entry's `plainNames` value
 * @returns {(T | (T & { display: string, closedLabel: string, rec?: boolean }) |
 *   (T & { display: string, closedLabel: string, rec?: boolean, group: string,
 *   subgroup: string | null, groupBlurb?: string, subgroupBlurb?: string }))[]}
 */
export function decorateOptions(options, kind) {
  const overlay = plainNames.value ? db(kind) : null;
  if (!overlay) return options;
  const entries = overlay.entries;
  const r = ranks(entries);
  const keyed = options.map((o, i) => {
    const e = own(entries, o.label);
    if (!e) return { o, key: [1, 0, 0, 0, i] };
    // A flat overlay carries the two display fields and nothing else: emitting
    // `group: undefined` would still be a grouping key to the renderer, which
    // reads `o.group == null` to decide a row sits at the top level
    // (controls/comborows.js), so the keys are left off the object entirely.
    // `rec` rides the same way as the grouping keys: only where the overlay
    // says so, never as an undefined key (the renderer tests presence).
    const plain = {
      ...o,
      display: simplified(e.leaf),
      closedLabel: simplified(e.short),
      ...(e.rec ? { rec: true } : {}),
    };
    if (e.family == null) return { o: plain, key: [0, 0, 0, r.entry.get(o.label) || 0, i] };
    const decorated = {
      ...plain,
      group: e.family,
      subgroup: e.variant,
      groupBlurb: own(overlay.families, e.family),
      subgroupBlurb: e.variant == null ? undefined : own(overlay.variants, `${e.family}|${e.variant}`),
    };
    return {
      o: decorated,
      key: [
        0,
        r.family.get(e.family) || 0,
        r.variant.get(`${e.family}\0${e.variant || ""}`) || 0,
        r.entry.get(o.label) || 0,
        i,
      ],
    };
  });
  if (!PARTIAL.has(kind)) {
    keyed.sort(
      (a, b) =>
        a.key[0] - b.key[0] || a.key[1] - b.key[1] || a.key[2] - b.key[2] || a.key[3] - b.key[3] || a.key[4] - b.key[4],
    );
  }
  return keyed.map((k) => k.o);
}

/**
 * Whether a plain-annotated field takes the Simplified width: always while the
 * pref is Simplified, except for a partial overlay, which widens only when the
 * field lists a name it knows.
 * @param {string} kind the overlay section: an entry's `plainNames` value
 * @param {() => string[]} labels the field's raw engine names, read only for a partial overlay
 * @returns {boolean}
 */
export function plainWidens(kind, labels) {
  if (!plainNames.value) return false;
  if (!PARTIAL.has(kind)) return true;
  const overlay = db(kind);
  return !!overlay && labels().some((label) => own(overlay.entries, label) !== undefined);
}

/**
 * The closed control's text for a selection: its `short` when the pref is
 * Simplified and the overlay knows the name, the raw name otherwise.
 * @param {string} kind the overlay section: an entry's `plainNames` value
 * @param {string} label the selection's raw engine name
 * @returns {string}
 */
export function plainClosedLabel(kind, label) {
  const overlay = plainNames.value ? db(kind) : null;
  const e = overlay && own(overlay.entries, label);
  return e ? simplified(e.short) : label;
}

/**
 * The raw engine name, surfaced only where Simplified display has replaced it:
 * the name itself when the pref is Simplified and the overlay knows it, ""
 * otherwise. An unknown name renders raw everywhere already, so repeating it
 * would be noise — same for the whole list in Standard mode.
 * @param {string} kind the overlay section: an entry's `plainNames` value
 * @param {string} label the raw engine name
 * @returns {string}
 */
export function plainTrueName(kind, label) {
  const overlay = plainNames.value ? db(kind) : null;
  return overlay && own(overlay.entries, label) ? label : "";
}
