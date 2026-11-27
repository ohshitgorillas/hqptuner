// Rendered suite for the Display popover in the frame the entry composes (hqptuner/static/app.js): the panel the Source
// header's Display trigger opens, holding the spectrum's style, its colors and its delay, and nothing else: the page's
// Range, the Frequency span, the Meters pick, the Levels floor and the VU reference are on the Source header
// (tests/js/components/faceplate/source-head.test.js). What it offers is read off its own markup, and a pick writes the
// preference it names. Where the trigger sits is the page suite's (tests/js/components/faceplate/page.test.js).
//
// The panel is found as the `div` carrying the popover's id in `data-pop`, wherever in the frame it is drawn; its
// fields by their engraved labels, its options by their values in `data-v`, the preferences' own identifiers. A pick is
// fired through the vnode seam (tests/js/support/vnodeseam.js), since server rendering fires no events. The spectrum's
// color suite is read off the prefs module's namespace with optional access.
//
// Run: node --import ./tests/js/support/vendor-resolve.js --test tests/js/components/faceplate/display.test.js

import { test, beforeEach } from "node:test";
import assert from "node:assert/strict";

import { render } from "preact-render-to-string";

import { useStorage } from "../../support/storage.js";
import { html } from "../../../../hqptuner/static/lib/dom.js";
import { Faceplate } from "../../../../hqptuner/static/app.js";
import { body, openPopover, openStage } from "../../../../hqptuner/static/store/faceplate/view.js";
import { viewport } from "../../../../hqptuner/static/store/faceplate/plate.js";
import { setDisplayFormat, setSpectrumStyle, spectrumStyle } from "../../../../hqptuner/static/store/ui/prefs.js";
import * as uiPrefs from "../../../../hqptuner/static/store/ui/prefs.js";
import { pickValue } from "../../support/rendered/treewalk.js";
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

//: The popover's fields, by their engraved labels.
const FIELDS = ["Spectrum style", "Colors", "Spectrum delay"];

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
  test(`test_at_${format}_the_display_popover_holds_spectrum_style_colors_and_spectrum_delay_only`, () => {
    setDisplayFormat(format);
    assert.deepEqual(panelFields(), FIELDS);
  });
}
