// Behavioral suite for `sdm_nocleanup` on the Output tab: HQPlayer 6.3's switch
// for skipping the source cleanup filter on DSD sources, in the DSD half of the
// SDM chain card. The daemon's own /config form says whether it has the setting,
// so a form without the field is HQPlayer 6.2 and gets no control.
//
// Policy (docs/testing.md): public API only, one assertion per test, fakes at
// the wire. Every case goes through the exported `Output`, driven by the store's
// source signals over a faked wire, and finds the control by its schema key.
// The source-format facet stands at "both", which opens the DSD half.
//
// Run: node --import ./tests/js/support/vendor-resolve.js --test tests/js/components/tabs/conversioncards-nocleanup.test.js

import test from "node:test";
import assert from "node:assert/strict";
import { render } from "preact-render-to-string";

import { html } from "../../../../hqptuner/static/lib/dom.js";
import { Output } from "../../../../hqptuner/static/components/tabs/OutputTab.js";
import {
  config,
  matrixConfig,
  metadata,
  engineState,
  enums,
  previewConfig,
} from "../../../../hqptuner/static/store/signals.js";
import { schema } from "../../../../hqptuner/static/store/schema.js";
import { isDirty } from "../../../../hqptuner/static/store/resolve.js";
import { discardAll, edit } from "../../../../hqptuner/static/store/actions.js";
import { resetNarrowing, nSrcFormat } from "../../../../hqptuner/static/store/narrow/state.js";
import { stagingWire } from "../../support/wire/wire.js";
import { section } from "../../support/tabform.js";
import { SUBHEADS, subsection } from "../../support/chainsubsections.js";
import { keyed, text } from "../../support/markup.js";

const KEY = "sdm_nocleanup";
const [, FROM_DSD] = SUBHEADS;

/** @param {string} name @param {boolean} value */
const box = (name, value) => ({ name, type: "checkbox", value });

/**
 * @param {{ running?: boolean, preview?: Record<string, string> | null }} [start] `running` is the box on the daemon's
 *   form, undefined for a form that has none
 */
async function reset({ running, preview = null } = {}) {
  const w = stagingWire();
  engineState.value = {};
  enums.value = null;
  metadata.value = null;
  resetNarrowing();
  matrixConfig.value = { fields: [] };
  const fields = running === undefined ? [] : [box(KEY, running)];
  config.value = { fields: [box("direct_sdm", false), ...fields], file: { mode: "sdm" }, active: "", profiles: null };
  await discardAll(); // drops a standing preview too, so the case's own comes after it
  previewConfig.value = preview;
  nSrcFormat.value = "both";
  return w;
}

const dsdHalf = () => subsection(section(render(html`<${Output} />`), "sdm-chain"), FROM_DSD);
const control = () => keyed(dsdHalf(), KEY).html;
const checked = () => /<input[^>]*\schecked\b/.test(control());
const keys = () => [...dsdHalf().matchAll(/data-k="([^"]*)"/g)].map((m) => m[1]);

test("test_the_control_stands_last_in_the_sdm_cards_dsd_half", async () => {
  await reset({ running: false });
  assert.deepEqual(keys().slice(-2), ["direct_sdm", KEY]);
});

test("test_the_control_reads_as_its_catalog_label", async () => {
  await reset({ running: false });
  assert.ok(text(keyed(dsdHalf(), KEY)).includes(schema[KEY].label));
});

for (const running of [true, false]) {
  test(`test_the_control_is_${running ? "on" : "off"}_as_the_daemons_form_has_it`, async () => {
    await reset({ running });
    assert.equal(checked(), running);
  });
}

test("test_a_change_is_staged_under_the_daemons_field_name", async () => {
  const w = await reset({ running: false });
  await edit(KEY, "1");
  assert.deepEqual(w.staged.http, { [KEY]: "1" });
});

for (const [what, preview] of /** @type {[string, Record<string, string> | null][]} */ ([
  ["", null],
  ["_over_a_preset_that_holds_the_setting", { mode: "sdm", [KEY]: "1" }],
])) {
  test(`test_a_form_without_the_field_gets_no_control${what}`, async () => {
    await reset({ preview });
    assert.deepEqual(keys().slice(-1), ["direct_sdm"]);
  });
}

// --- a previewed preset ---------------------------------------------------------
// 6.3 leaves the attribute out of a config until it is set, so a preset without
// it has the setting off. An empty preview is one whose read failed.

for (const { what, running, preview, shown } of [
  { what: "without_the_setting_shows_it_off", running: true, preview: { mode: "sdm" }, shown: false },
  { what: "with_the_setting_shows_it_on", running: false, preview: { mode: "sdm", [KEY]: "1" }, shown: true },
  { what: "that_could_not_be_read_shows_what_runs", running: true, preview: {}, shown: true },
]) {
  test(`test_a_previewed_preset_${what}`, async () => {
    await reset({ running, preview });
    assert.equal(checked(), shown);
  });
}

test("test_switching_it_on_over_a_preset_without_it_is_a_change", async () => {
  await reset({ running: true, preview: { mode: "sdm" } });
  await edit(KEY, "1");
  assert.equal(isDirty(KEY), true);
});
