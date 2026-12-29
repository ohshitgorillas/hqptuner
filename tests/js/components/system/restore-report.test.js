// Behavioral suite for the status line under the backup upload when the answer carries
// a report of what the restore left behind, as a Mac daemon's does
// (components/system/SystemHardware.js, docs/openapi.json `RestoreAnswer`).
//
// The upload is fired through the renderer's vnode seam (support/vnodeseam.js), since
// SSR renders the picker but cannot use it. The device names and the setting's key are
// the fixture's; every sentence is copy and is only compared with another line the row
// showed (docs/testing.md rule 9).
//
// Run: node --import ./tests/js/support/vendor-resolve.js --test tests/js/components/system/restore-report.test.js

import test from "node:test";
import assert from "node:assert/strict";

import { html } from "../../../../hqptuner/static/lib/dom.js";
import { BackupRestoreRow } from "../../../../hqptuner/static/components/system/SystemHardware.js";
import { ok, stagingWire, quiesce } from "../../support/wire/wire.js";
import { renderTree } from "../../support/vnodeseam.js";
import { classes, elements, text } from "../../support/markup.js";

const WANTED = "Dachstein DAC";
const IN_USE = "Kitchen Speaker";

const LANDED = { applied: true, attempts: 1, active: null, replaced: [], saved_profile: null };
const ON_ANOTHER_DEVICE = {
  ...LANDED,
  replaced: [{ field: "coreaudio_device", wanted: WANTED, in_use: IN_USE }],
};

/**
 * The report of a restore that left `field` as it was. No control edits these fields, so
 * the line names each by its own words.
 *
 * @param {string} field
 */
const leftBehind = (field) => ({ reason: "unconverged", diff: { [field]: { want: "1", got: "0" } } });

/**
 * The status line once an upload was answered with this report, or with none.
 *
 * @param {object} [persistent]
 * @returns {Promise<string>}
 */
async function lineAfter(persistent) {
  const w = stagingWire({
    routes: (asked) => (asked === "/api/restore" ? ok({ bytes: 9, ...(persistent && { persistent }) }) : undefined),
  });
  const picker = renderTree(html`<${BackupRestoreRow} />`).seen.find((v) => v.props?.type === "file");
  if (!picker) throw new Error("the row renders no file picker");
  const target = { files: [new File(["<hqplayerd/>"], "backup.xml", { type: "text/xml" })] };
  await /** @type {(e: unknown) => unknown} */ (picker.props.onChange)({ target });
  await quiesce(w);
  const line = elements(renderTree(html`<${BackupRestoreRow} />`).out).find((el) => classes(el).includes("hw-status"));
  if (!line) throw new Error("the row renders no status line");
  return text(line);
}

for (const word of ["zither", "ocarina"]) {
  test(`test_a_restore_that_left_the_${word}_setting_behind_names_it`, async () => {
    assert.match(await lineAfter(leftBehind(`${word}_level`)), new RegExp(`${word} level`));
  });
}

test("test_a_restore_that_did_not_land_does_not_show_what_a_landed_one_shows", async () => {
  const landed = await lineAfter(LANDED);
  assert.ok(!(await lineAfter(leftBehind("zither_level"))).includes(landed));
});

test("test_a_restore_onto_another_device_names_the_wanted_device_and_then_the_one_in_use", async () => {
  const said = await lineAfter(ON_ANOTHER_DEVICE);
  assert.deepEqual(said.match(new RegExp(`${WANTED}|${IN_USE}`, "g")), [WANTED, IN_USE]);
});

test("test_a_restore_onto_another_device_is_told_after_what_a_landed_one_shows", async () => {
  const landed = await lineAfter(LANDED);
  assert.ok((await lineAfter(ON_ANOTHER_DEVICE)).startsWith(`${landed} `));
});

test("test_an_answer_without_a_report_reads_as_a_landed_restore_does", async () => {
  const landed = await lineAfter(LANDED);
  assert.equal(await lineAfter(), landed);
});
