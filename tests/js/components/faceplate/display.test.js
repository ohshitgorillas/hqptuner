// Rendered suite for the Display popover in the frame the entry composes (hqptuner/static/app.js): the panel the Source
// header's Display trigger opens, holding the spectrum's style, its colors and its delay, and the meter rows where the
// Source header's one row does not hold them: the page's Range and the Frequency span are on the Source header at every
// size, and the Meters pick, the Levels floor and the VU reference with them where the plate is wide enough
// (tests/js/components/faceplate/source-head.test.js), else here, between Colors and the delay, in the wording they
// shipped with. What it offers is read off its own markup, and a pick writes the preference it names. Where the trigger
// sits is the page suite's (tests/js/components/faceplate/page.test.js).
//
// The panel is found as the `div` carrying the popover's id in `data-pop`, wherever in the frame it is drawn; its
// fields by their engraved labels, its options by their values in `data-v`, the preferences' own identifiers. A pick is
// fired through the vnode seam (tests/js/support/vnodeseam.js), since server rendering fires no events. The spectrum's
// color suite is read off the prefs module's namespace with optional access.
//
// Run: node --import ./tests/js/support/vendor-resolve.js --test tests/js/components/faceplate/display.test.js

import { test, beforeEach } from "node:test";
import assert from "node:assert/strict";

import { h } from "preact";
import { render } from "preact-render-to-string";

import { useStorage } from "../../support/storage.js";
import { html } from "../../../../hqptuner/static/lib/dom.js";
import { Faceplate } from "../../../../hqptuner/static/app.js";
import { body, openPopover, openStage } from "../../../../hqptuner/static/store/faceplate/view.js";
import { viewport } from "../../../../hqptuner/static/store/faceplate/plate.js";
import {
  meterFloor,
  meters,
  setDisplayFormat,
  setMeterFloor,
  setMeters,
  setSpectrumStyle,
  setVuReference,
  spectrumStyle,
  vuReference,
} from "../../../../hqptuner/static/store/ui/prefs.js";
import * as uiPrefs from "../../../../hqptuner/static/store/ui/prefs.js";
import { pickValue } from "../../support/rendered/treewalk.js";
import { renderTree } from "../../support/vnodeseam.js";
import { attr, classes, elements, text } from "../../support/markup.js";

//: The Display popover's id, which its trigger and its panel both carry as `data-pop`.
const DISPLAY = "display";

// Two spectrum styles, as the store holds them: the trace, and one other so a pick of it shows.
const TRACE = "trace";
const RIDGES = "ridges";
//: The Fade style, as the store holds it.
const FADE = "fade";

//: A window larger than every format, so a chosen format is laid out as itself.
const LARGE = { w: 1500, h: 1100 };

//: The plate's formats.
const FORMATS = ["compact", "normal", "expanded"];

//: The popover's fields, by their engraved labels, and the meter rows it holds when the header does not.
const STYLE = "Spectrum style";
const COLORS = "Colors";
const DELAY = "Spectrum delay";
const METERS = "Meters";
const FLOOR = "Levels floor dBFS";
const VU_REF = "VU reference dBFS";

//: The fields the popover never holds: the header's Range and Frequency span, and the retired Range buttons.
const MOVED = ["Range dB", "Frequency span", "Range buttons"];

//: Auto's slim layout in the widest window it stretches to, where the header holds the meter switches.
const AUTO_SLIM_WIDEST = { w: 1366, h: 819 };

// The two meters, as the store holds them.
const LEVELS = "levels";
const VU = "vu";

// Values on offer, as the store holds them in dBFS: a Levels floor and a VU reference to start from, and another of
// each so a pick of it shows.
const FLOOR_START = "-48";
const FLOOR_PICKED = "-90";
const VU_START = "-14";
const VU_PICKED = "-20";

// Two color suites, as the store holds them: the one each case starts from, and another so a pick of it shows.
const MONO = "mono";
const INFERNO = "inferno";

/**
 * The spectrum's Colors surface on the prefs module.
 *
 * @type {{ setSpectrumStyle(v: string): void, spectrumColors?: { value: string }, setSpectrumColors?(v: string): void }}
 */
const colorsStore = uiPrefs;

beforeEach(() => {
  useStorage();
  body.value = "chain";
  openStage.value = null;
  setSpectrumStyle(TRACE);
  colorsStore.setSpectrumColors?.(MONO);
  viewport.value = LARGE;
  setMeters(LEVELS);
  setMeterFloor(FLOOR_START);
  setVuReference(VU_START);
  openPopover.value = DISPLAY;
});

/**
 * Pick the option carrying value `v`, or nothing when no button in the frame carries it.
 *
 * @param {string} v
 */
const pick = (v) => pickValue(html`<${Faceplate} />`, v);

test("test_picking_a_spectrum_style_in_the_display_popover_sets_it", () => {
  pick(RIDGES);
  assert.equal(spectrumStyle.value, RIDGES);
});

test("test_picking_fade_in_the_display_popover_sets_it", () => {
  pick(FADE);
  assert.equal(spectrumStyle.value, FADE);
});

test("test_picking_a_colors_suite_in_the_display_popover_sets_it", () => {
  pick(INFERNO);
  assert.equal(colorsStore.spectrumColors?.value, INFERNO);
});

/** @typedef {import("../../support/vnodeseam.js").VNode} VNode */

/**
 * Every vnode under `node`, a component's rendered output included.
 *
 * @param {unknown} node
 * @param {VNode[]} acc
 * @returns {VNode[]}
 */
function walk(node, acc = []) {
  if (Array.isArray(node)) {
    node.forEach((child) => walk(child, acc));
    return acc;
  }
  if (!node || typeof node !== "object" || !("type" in node)) return acc;
  const vnode = /** @type {VNode} */ (node);
  if (typeof vnode.type === "function") {
    acc.push(...renderTree(h(/** @type {any} */ (vnode.type), vnode.props)).seen);
  } else {
    acc.push(vnode, ...walk(vnode.props?.children));
  }
  return acc;
}

/**
 * Pick the option carrying value `v` inside the Display panel, or nothing when the panel holds no button carrying it.
 *
 * @param {string} v
 */
function pickInPanel(v) {
  const { seen } = renderTree(html`<${Faceplate} />`);
  const panel = seen.find((n) => n.type === "div" && n.props?.["data-pop"] === DISPLAY);
  const fn = walk(panel?.props.children).find((n) => n.type === "button" && n.props?.["data-v"] === v)?.props.onClick;
  if (typeof fn === "function") fn({ preventDefault() {}, stopPropagation() {} });
}

/** The engraved labels of the fields the Display panel holds, in order. */
function panelFields() {
  const panel = elements(render(html`<${Faceplate} />`)).find(
    (e) => e.name === "div" && attr(e, "data-pop") === DISPLAY,
  );
  return elements(panel?.html ?? "")
    .filter((e) => classes(e).includes("cl"))
    .map((e) => text(e));
}

for (const format of FORMATS) {
  test(`test_at_${format}_the_display_popover_holds_no_range_or_frequency_span_or_range_buttons`, () => {
    setDisplayFormat(format);
    assert.deepEqual(
      panelFields().filter((field) => MOVED.includes(field)),
      [],
    );
  });
}

test("test_at_expanded_the_display_popover_holds_spectrum_style_colors_and_spectrum_delay_only", () => {
  setDisplayFormat("expanded");
  assert.deepEqual(panelFields(), [STYLE, COLORS, DELAY]);
});

for (const format of ["compact", "normal"]) {
  test(`test_at_${format}_with_levels_picked_the_display_popover_adds_meters_and_levels_floor_after_colors`, () => {
    setDisplayFormat(format);
    assert.deepEqual(panelFields(), [STYLE, COLORS, METERS, FLOOR, DELAY]);
  });

  test(`test_at_${format}_with_vu_picked_the_display_popover_adds_meters_and_vu_reference_after_colors`, () => {
    setDisplayFormat(format);
    setMeters(VU);
    assert.deepEqual(panelFields(), [STYLE, COLORS, METERS, VU_REF, DELAY]);
  });

  test(`test_at_${format}_picking_vu_in_the_display_popover_sets_the_meters_pick`, () => {
    setDisplayFormat(format);
    pickInPanel(VU);
    assert.equal(meters.value, VU);
  });

  test(`test_at_${format}_picking_a_levels_floor_in_the_display_popover_sets_it`, () => {
    setDisplayFormat(format);
    pickInPanel(FLOOR_PICKED);
    assert.equal(meterFloor.value, FLOOR_PICKED);
  });

  test(`test_at_${format}_picking_a_vu_reference_in_the_display_popover_sets_it`, () => {
    setDisplayFormat(format);
    setMeters(VU);
    pickInPanel(VU_PICKED);
    assert.equal(vuReference.value, VU_PICKED);
  });
}

test("test_where_the_header_holds_the_meter_switches_the_display_popover_does_not", () => {
  setDisplayFormat("auto");
  viewport.value = AUTO_SLIM_WIDEST;
  assert.deepEqual(panelFields(), [STYLE, COLORS, DELAY]);
});
