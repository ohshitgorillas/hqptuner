// Behavioral suite for the Max pre-ringing control, the 6.3 `ringlimit` on the
// live <matrix>, staged and read as `matrix_ringlimit`.
//
// Its value comes from HQPlayer's config file only. The daemon's /matrix page
// also reports a `ringlimit` field, but a config with no `ringlimit` reads as
// blank whatever that page says, so nothing is written until the user sets a
// value. Driven through the exported store signals and the real `edit()` against
// a staging wire (docs/testing.md rule 4), never by assigning to the staged
// buffer.
//
// Run: node --import ./tests/js/support/vendor-resolve.js --test tests/js/components/matrix/ringlimit.test.js

import test from "node:test";
import assert from "node:assert/strict";

import { config, matrixConfig } from "../../../../hqptuner/static/store/signals.js";
import { discardAll, edit } from "../../../../hqptuner/static/store/actions.js";
import { effective, isDirty } from "../../../../hqptuner/static/store/resolve.js";
import { stagingWire, quiesce } from "../../support/wire/wire.js";

const KEY = "matrix_ringlimit";

/**
 * @param {{ file?: Record<string, string>, page?: string }} [opts]
 *   `file` is the config file half of /api/config; `page` is the value the
 *   daemon's /matrix page reports for its `ringlimit` field.
 */
async function reset({ file = {}, page = "7.5" } = {}) {
  const w = stagingWire();
  matrixConfig.value = {
    fields: [{ name: "ringlimit", type: "number", value: page }],
    rows: [],
    live_profiles: [],
    live_active: "[Default]",
    file_profiles: {},
  };
  config.value = { fields: [], file: { ...file }, active: "", profiles: null };
  await discardAll();
  return w;
}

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
