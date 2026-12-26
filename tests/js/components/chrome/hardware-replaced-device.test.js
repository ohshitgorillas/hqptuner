// Behavioral suite for the Hardware acceleration card's status when an apply landed
// but HQPlayer put another output device in place of the wanted one
// (components/system/SystemHardware.js). The report names both devices
// (docs/openapi.json `ReplacedDevice`); the card shows them after its usual success
// text, as a warning.
//
// The apply is fired through the renderer's vnode seam (support/vnodeseam.js), since
// SSR renders the control but cannot click it. The device names are the fixture's;
// the sentence around them is copy (docs/testing.md rule 9).
//
// Run: node --import ./tests/js/support/vendor-resolve.js --test tests/js/components/chrome/hardware-replaced-device.test.js

import test from "node:test";
import assert from "node:assert/strict";

import { html } from "../../../../hqptuner/static/lib/dom.js";
import { HardwareCard } from "../../../../hqptuner/static/components/system/SystemHardware.js";
import { ok, stagingWire, quiesce } from "../../support/wire/wire.js";
import { renderTree } from "../../support/vnodeseam.js";
import { classes, elements, text } from "../../support/markup.js";

const WANTED = "Dachstein DAC";
const IN_USE = "Kitchen Speaker";
const REPLACED = [{ field: "coreaudio_device", wanted: WANTED, in_use: IN_USE }];

/**
 * The card's status line once an apply answered with these devices replaced.
 *
 * @param {typeof REPLACED} replaced
 */
async function statusAfter(replaced) {
  const w = stagingWire({
    routes: (asked) =>
      asked === "/api/engine" ? ok({ report: { verified: { applied: true }, replaced }, autosaved: null }) : undefined,
  });
  const button = renderTree(html`<${HardwareCard} />`).seen.find((v) => v.props?.["data-testid"] === "hw-apply");
  if (!button) throw new Error("the card renders no apply button");
  await /** @type {() => unknown} */ (button.props.onClick)();
  await quiesce(w);
  const line = elements(renderTree(html`<${HardwareCard} />`).out).find((el) => classes(el).includes("hw-status"));
  if (!line) throw new Error("the card renders no status line");
  return line;
}

for (const { replaced, outcome } of [
  { replaced: [], outcome: "ok" },
  { replaced: REPLACED, outcome: "warn" },
]) {
  test(`test_a_confirmed_apply_with_${replaced.length}_devices_replaced_reads_as_${outcome}`, async () => {
    assert.deepEqual(classes(await statusAfter(replaced)), ["hw-status", outcome]);
  });
}

test("test_the_replaced_device_is_told_after_the_cards_usual_success_text", async () => {
  const usual = text(await statusAfter([]));
  assert.ok(text(await statusAfter(REPLACED)).startsWith(`${usual} `));
});

test("test_the_card_names_the_wanted_device_and_then_the_one_in_use", async () => {
  const said = text(await statusAfter(REPLACED));
  assert.deepEqual(said.match(new RegExp(`${WANTED}|${IN_USE}`, "g")), [WANTED, IN_USE]);
});
