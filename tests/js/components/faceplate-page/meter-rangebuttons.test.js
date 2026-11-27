// Rendered suite for the page's spectrum on hqptuner/static/components/faceplate/page/SourceMeter.js: it draws no −/+
// Range keys in its corner at any display format, not even in a browser whose stored choice was to show them. The Range
// is the Source header's switch alone (tests/js/components/faceplate/source-head.test.js).
//
// Renders through preact-render-to-string. The stream reaches the store at the wire, as in meter.test.js: meter feed
// events through the EventSource fake, playback through a fresh /api/status object. The stored choice is the one the
// browser held when the preferences module was first imported, so it is seeded at file scope in the preferences' own
// storage encoding for shown and only then are the modules pulled in. The keys are found by `data-testid`.
// The engine plays only while /api/health reports the connection Ready, so every case starts on a Ready connection.
//
// Run: node --import ./tests/js/support/vendor-resolve.js --test tests/js/components/faceplate-page/meter-rangebuttons.test.js

import test, { beforeEach } from "node:test";
import assert from "node:assert/strict";
import { render } from "preact-render-to-string";

import { useStorage } from "../../support/storage.js";
import { attr, elements } from "../../support/markup.js";

// The stored choice a browser that had switched the keys on holds, in the boolean preferences' encoding of shown.
useStorage().setItem("hqptuner.rangeButtons", "1");

const { html } = await import("../../../../hqptuner/static/lib/dom.js");
const { SourceMeter } = await import("../../../../hqptuner/static/components/faceplate/page/SourceMeter.js");
const { health } = await import("../../../../hqptuner/static/store/signals.js");
const { setDisplayFormat } = await import("../../../../hqptuner/static/store/ui/prefs.js");
const { viewport } = await import("../../../../hqptuner/static/store/faceplate/plate.js");
const { stream } = await import("../../support/rendered/pagefixtures.js");

//: A window larger than every format, so a chosen format is laid out as itself.
const LARGE = { w: 1500, h: 1100 };

/** The lifecycle generation of the Ready connection every case starts on. */
const GEN = 3;

// The keys the corner once held, by `data-testid`.
const KEYS = ["range-wider", "range-narrower"];

beforeEach(() => {
  health.value = { phase: "Ready", generation: GEN };
  viewport.value = LARGE;
  stream();
});

for (const format of ["compact", "normal", "expanded"]) {
  test(`test_at_${format}_with_the_keys_stored_shown_the_spectrum_draws_no_range_keys`, () => {
    setDisplayFormat(format);
    const keys = elements(render(html`<${SourceMeter} />`)).filter((e) => KEYS.includes(attr(e, "data-testid") ?? ""));
    assert.equal(keys.length, 0);
  });
}
