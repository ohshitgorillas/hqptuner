// Rendered suite for the options the page's Source section carries on its header line, in the frame the entry composes
// (hqptuner/static/app.js): after the hairline, inline view switches for the page's Range, the spectrum's Frequency
// span, the Meters pick, the Levels floor and the VU reference, and the Display trigger last. Range and Frequency span
// show at every format; Meters shows where the Source meter is slim (Compact and Normal) and offers the pick; the
// Levels floor shows while the level bars show and the VU reference while the VU meters show, so at Expanded both and
// at Compact and Normal the one the Meters pick names. They show with a stream playing and with none. A pick on a
// switch writes the setting the Display popover's row wrote before the move, and the switch lights the value in force.
// What each setting does to the spectrum is the store's and SourceMeter's suites'.
//
// Each switch is found by its machine identity in `data-testid`, inside the Source section's header line (the `sh`
// element); its options by their values in `data-v`, the preferences' own identifiers; a lit option carries the `on`
// class. The format is chosen through the prefs module's setter in a window larger than every format. A pick is fired
// through the vnode seam (tests/js/support/vnodeseam.js), since server rendering fires no events; a component among a
// switch's children is rendered on its own so its buttons are reached too.
//
// Run: node --import ./tests/js/support/vendor-resolve.js --test tests/js/components/faceplate/source-head.test.js

import { test, beforeEach } from "node:test";
import assert from "node:assert/strict";
import { h } from "preact";
import { render } from "preact-render-to-string";

import { useStorage } from "../../support/storage.js";
import { html } from "../../../../hqptuner/static/lib/dom.js";
import { Faceplate } from "../../../../hqptuner/static/app.js";
import { engineStatus } from "../../../../hqptuner/static/store/signals.js";
import {
  body,
  freqSpan,
  openPopover,
  openStage,
  setFreqSpan,
} from "../../../../hqptuner/static/store/faceplate/view.js";
import { viewport } from "../../../../hqptuner/static/store/faceplate/plate.js";
import {
  METER_FLOORS,
  METER_RANGES,
  VU_REFERENCES,
  meterFloor,
  meters,
  pageRange,
  setDisplayFormat,
  setMeterFloor,
  setMeters,
  setPageRange,
  setVuReference,
  vuReference,
} from "../../../../hqptuner/static/store/ui/prefs.js";
import { attr, classes, elements } from "../../support/markup.js";
import { renderTree } from "../../support/vnodeseam.js";

/** @typedef {import("../../support/vnodeseam.js").VNode} VNode */

// The machine identities of the five switches.
const RANGE = "source-range";
const SPAN = "source-span";
const METERS = "source-meters";
const FLOOR = "source-floor";
const VU_REF = "source-vu";
const SWITCHES = [RANGE, SPAN, METERS, FLOOR, VU_REF];

//: The Display popover's id, which its trigger carries as `data-pop`.
const DISPLAY = "display";

const SLIM_FORMATS = ["compact", "normal"];
const EXPANDED = "expanded";

//: A window larger than every format, so a chosen format is laid out as itself.
const LARGE = { w: 1500, h: 1100 };

// The two meters, as the store holds them.
const LEVELS = "levels";
const VU = "vu";

// The owner's offered values: the cases pick by place in the offered set, never by value.
const [FIRST_RANGE = ""] = METER_RANGES;
const LAST_RANGE = METER_RANGES.at(-1) ?? "";
const [FIRST_FLOOR = ""] = METER_FLOORS;
const LAST_FLOOR = METER_FLOORS.at(-1) ?? "";
const [FIRST_REF = ""] = VU_REFERENCES;
const LAST_REF = VU_REFERENCES.at(-1) ?? "";

// The frequency spans, as the store holds them.
const FULL = "full";
const QUARTER = "quarter";

/** A stream playing: the engine's state "2" under live metering. */
const PLAYING = { status: { state: "2" }, metering: true, metadata: { samplerate: "44100" } };

/**
 * Lay the plate out at `format`, with a stream playing or none.
 *
 * @param {string} format
 * @param {boolean} playing
 */
function setup(format, playing) {
  useStorage();
  body.value = "chain";
  openStage.value = null;
  openPopover.value = null;
  viewport.value = LARGE;
  engineStatus.value = playing ? PLAYING : null;
  setDisplayFormat(format);
  setMeters(LEVELS);
  setPageRange(FIRST_RANGE);
  setFreqSpan(FULL);
  setMeterFloor(FIRST_FLOOR);
  setVuReference(FIRST_REF);
}

beforeEach(() => setup(EXPANDED, false));

/** The Source section's header line, as markup. */
function sourceHead() {
  const all = elements(render(html`<${Faceplate} />`));
  const sec = all.find((e) => e.name === "section" && attr(e, "data-stage") === "source");
  return elements(sec?.html ?? "").find((e) => classes(e).includes("sh"));
}

/**
 * What the Source header carries, left to right: the hairline, each switch by its identity and the Display trigger.
 *
 * @returns {string[]}
 */
function carried() {
  const head = sourceHead();
  if (!head) return ["no Source header"];
  return elements(head.html)
    .sort((a, b) => a.start - b.start)
    .flatMap((e) => {
      if (classes(e).includes("ln")) return ["hairline"];
      const id = attr(e, "data-testid");
      if (id && SWITCHES.includes(id)) return [id];
      return e.name === "button" && attr(e, "data-pop") === DISPLAY ? [DISPLAY] : [];
    });
}

/**
 * The values a header switch shows lit.
 *
 * @param {string} id
 * @returns {string[]}
 */
function lit(id) {
  const sw = elements(sourceHead()?.html ?? "").find((e) => attr(e, "data-testid") === id);
  return elements(sw?.html ?? "")
    .filter((e) => e.name === "button" && classes(e).includes("on"))
    .map((e) => attr(e, "data-v") ?? "");
}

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
 * Press the option carrying `v` on the header switch `id`, or nothing when the switch holds no such option.
 *
 * @param {string} id
 * @param {string} v
 */
function pick(id, v) {
  const { seen } = renderTree(html`<${Faceplate} />`);
  const sw = seen.find((n) => n.type === "div" && n.props?.["data-testid"] === id);
  const hit = walk(sw?.props.children).find((n) => n.type === "button" && n.props?.["data-v"] === v);
  const fn = hit?.props.onClick;
  if (typeof fn === "function") fn({ preventDefault() {}, stopPropagation() {} });
}

/**
 * What the header carries at a format and Meters pick, in order.
 *
 * @param {string[]} switches
 */
const header = (switches) => ["hairline", ...switches, DISPLAY];

for (const playing of [false, true]) {
  const stream = playing ? "with_a_stream" : "with_no_stream";

  test(`test_${stream}_at_expanded_the_source_header_carries_range_span_floor_and_vu_before_display`, () => {
    setup(EXPANDED, playing);
    assert.deepEqual(carried(), header([RANGE, SPAN, FLOOR, VU_REF]));
  });

  test(`test_${stream}_at_expanded_the_meters_pick_does_not_change_what_the_header_carries`, () => {
    setup(EXPANDED, playing);
    setMeters(VU);
    assert.deepEqual(carried(), header([RANGE, SPAN, FLOOR, VU_REF]));
  });

  for (const format of SLIM_FORMATS) {
    test(`test_${stream}_at_${format}_with_levels_picked_the_header_carries_range_span_meters_and_floor`, () => {
      setup(format, playing);
      assert.deepEqual(carried(), header([RANGE, SPAN, METERS, FLOOR]));
    });

    test(`test_${stream}_at_${format}_with_vu_picked_the_header_carries_range_span_meters_and_vu_reference`, () => {
      setup(format, playing);
      setMeters(VU);
      assert.deepEqual(carried(), header([RANGE, SPAN, METERS, VU_REF]));
    });
  }
}

test("test_picking_a_range_on_the_source_header_sets_it", () => {
  pick(RANGE, LAST_RANGE);
  assert.equal(pageRange.value, LAST_RANGE);
});

test("test_the_source_header_lights_only_the_range_in_force", () => {
  setPageRange(LAST_RANGE);
  assert.deepEqual(lit(RANGE), [LAST_RANGE]);
});

test("test_picking_a_frequency_span_on_the_source_header_sets_it", () => {
  pick(SPAN, QUARTER);
  assert.equal(freqSpan.value, QUARTER);
});

test("test_the_source_header_lights_only_the_frequency_span_in_force", () => {
  setFreqSpan(QUARTER);
  assert.deepEqual(lit(SPAN), [QUARTER]);
});

test("test_picking_a_levels_floor_on_the_source_header_sets_it", () => {
  pick(FLOOR, LAST_FLOOR);
  assert.equal(meterFloor.value, LAST_FLOOR);
});

test("test_the_source_header_lights_only_the_levels_floor_in_force", () => {
  setMeterFloor(LAST_FLOOR);
  assert.deepEqual(lit(FLOOR), [LAST_FLOOR]);
});

test("test_picking_a_vu_reference_on_the_source_header_sets_it", () => {
  pick(VU_REF, LAST_REF);
  assert.equal(vuReference.value, LAST_REF);
});

test("test_the_source_header_lights_only_the_vu_reference_in_force", () => {
  setVuReference(LAST_REF);
  assert.deepEqual(lit(VU_REF), [LAST_REF]);
});

for (const format of SLIM_FORMATS) {
  test(`test_at_${format}_picking_vu_on_the_source_header_sets_the_meters_pick`, () => {
    setup(format, false);
    pick(METERS, VU);
    assert.equal(meters.value, VU);
  });

  test(`test_at_${format}_the_source_header_lights_only_the_meters_pick_in_force`, () => {
    setup(format, false);
    setMeters(VU);
    assert.deepEqual(lit(METERS), [VU]);
  });
}
