// Behavioral suite for the Max pre-ringing control, the 6.3 `ringlimit` on the
// live <matrix>, staged and read as `matrix_ringlimit`.
//
// Its value comes from HQPlayer's config file only. The daemon's /matrix page
// also reports a `ringlimit` field, but a config with no `ringlimit` reads as
// blank whatever that page says, so nothing is written until the user sets a
// value. Driven through the exported store signals and the real `edit()` against
// a staging wire (docs/testing.md rule 4), never by assigning to the staged
// buffer. The rendered cases go through the exported `MatrixTab` and find the
// card and the control by their keys, never by their wording (rule 9).
//
// Run: node --import ./tests/js/support/vendor-resolve.js --test tests/js/components/matrix/ringlimit.test.js

import test from "node:test";
import assert from "node:assert/strict";
import { render } from "preact-render-to-string";

import { html } from "../../../../hqptuner/static/lib/dom.js";
import { MatrixTab } from "../../../../hqptuner/static/components/matrix/Tab.js";
import { config, matrixConfig, metadata } from "../../../../hqptuner/static/store/signals.js";
import { discardAll, edit } from "../../../../hqptuner/static/store/actions.js";
import { effective, isDirty } from "../../../../hqptuner/static/store/resolve.js";
import { showDescriptions } from "../../../../hqptuner/static/store/ui/prefs.js";
import { stagingWire, quiesce } from "../../support/wire/wire.js";
import { elements, hasAttr, hasLabel, keyed } from "../../support/markup.js";

const KEY = "matrix_ringlimit";

/**
 * @param {{ file?: Record<string, string>, page?: string, iir2fir?: string }} [opts]
 *   `file` is the config file half of /api/config; `page` is the value the
 *   daemon's /matrix page reports for its `ringlimit` field, and `iir2fir` the
 *   value it reports for IIR to FIR.
 */
async function reset({ file = {}, page = "7.5", iir2fir = "2" } = {}) {
  const w = stagingWire();
  showDescriptions.value = true;
  metadata.value = { settings: { dsp: { [KEY]: { tooltip: "Ringing prose." } } } };
  matrixConfig.value = {
    fields: [
      { name: "enabled", type: "checkbox", value: true },
      { name: "iir2fir", type: "select", value: iir2fir, options: [{ value: "0" }, { value: "2" }] },
      { name: "ringlimit", type: "number", value: page },
    ],
    rows: [],
    live_profiles: [],
    live_active: "[Default]",
    file_profiles: {},
  };
  config.value = { fields: [], file: { matrix_pipelines: "[]", ...file }, active: "", profiles: null };
  await discardAll();
  return w;
}

// The General card of the rendered tab, located by its card key.
const general = () => {
  const out = render(html`<${MatrixTab} />`);
  const i = out.indexOf('data-card="general"');
  return out.slice(out.lastIndexOf("<section", i), out.indexOf("</section>", i) + "</section>".length);
};

/** @param {string} card */
const fieldKeys = (card) => [...card.matchAll(/data-k="([^"]*)"/g)].map((m) => m[1]);

// The ringing limit's row, or null where the card renders none.
/** @param {string} card */
const row = (card) => (hasLabel(card, KEY) ? keyed(card, KEY) : null);

// Whether the row's input is disabled, or null where there is no row.
/** @param {string} card */
const inputDisabled = (card) => {
  const r = row(card);
  if (!r) return null;
  const input = elements(r.html).find((el) => el.name === "input");
  return input ? hasAttr(input, "disabled") : null;
};

// Where the row's prose sits: an inline note under it, a hover title on it.
// Null where there is no row.
/** @param {string} card */
const proseSites = (card) => {
  const r = row(card);
  if (!r) return null;
  const title = (/(^|\s)title="([^"]*)"/.exec(r.attrs) || [])[2] || "";
  return { note: r.html.includes('class="field-note"'), title: title !== "" };
};

test("the control shows the ringing limit the config file carries", async () => {
  await reset({ file: { matrix_ringlimit: "12.375" } });
  assert.equal(effective(KEY), "12.375");
});

// Blank is the zero value an absent control also reads as, so the baseline is
// observed through a change: entering the very value the /matrix page reports is
// an edit, because the control was blank and not showing that value.
test("with no ringing limit in the config the page's value is not the baseline", async () => {
  const w = await reset({ page: "7.5" });
  await edit(KEY, "7.5");
  await quiesce(w);
  assert.equal(isDirty(KEY), true);
});

test("an entered ringing limit is staged under matrix_ringlimit", async () => {
  const w = await reset();
  await edit(KEY, "0.25");
  await quiesce(w);
  assert.equal(w.staged.http.matrix_ringlimit, "0.25");
});

test("the general card carries the ringing limit directly after iir to fir", async () => {
  await reset();
  const keys = fieldKeys(general());
  assert.equal(keys[keys.indexOf("matrix_iir2fir") + 1], KEY);
});

test("the ringing limit stays editable while iir to fir is off", async () => {
  await reset({ iir2fir: "0" });
  assert.equal(inputDisabled(general()), false);
});

test("the ringing limit's prose is a hover title and not an inline note", async () => {
  await reset();
  assert.deepEqual(proseSites(general()), { note: false, title: true });
});
