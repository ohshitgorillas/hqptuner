// Behavioral suite for the output backends that carry DSD only inside a DoP
// stream, CoreAudio and WASAPI: SDM is out of reach while the backend's DoP
// switch is off, and the switch is held in place while the mode is SDM.
//
// None of it rests on a device announcement, so every fixture here leaves the
// capability unknown: a store that asked the announcement would gray and lock
// nothing. ASIO is the counter-case throughout, a local backend with its own DoP
// switch that is left alone.
//
// What a reason says is owner copy and no case here asserts it; a control is
// locked when it carries one.
//
// Policy (docs/testing.md): public API only, one assertion per test, no store
// function stubbed.
//
// Run: node --import ./tests/js/support/vendor-resolve.js --test tests/js/store/narrow/doponly.test.js

import test from "node:test";
import assert from "node:assert/strict";

import { grayModesByDevice } from "../../../../hqptuner/static/store/narrow/devicecaps.js";
import { grayReason } from "../../../../hqptuner/static/store/ui/graying.js";
import { GRAYED, MODE_OPTIONS, UNTOUCHED, marks, optionFor, reset } from "../../support/devicecaps-harness.js";

const MAC_DEVICE = "BuiltInSpeakerDevice";

// One local backend selected, with its own device and DoP switch on the form.
/**
 * @param {string} backend
 * @param {boolean} dop
 * @param {string} [mode]
 */
const on = (backend, dop, mode) => ({
  backend,
  mode,
  local: [
    { name: `${backend}_device`, value: MAC_DEVICE },
    { name: `${backend}_dop`, value: dop },
  ],
});

/**
 * @param {string} key
 * @returns {boolean}
 */
const locked = (key) => grayReason(key) !== "";

// --- SDM is out of reach without DoP -------------------------------------------

test("test_the_sdm_mode_is_grayed_on_coreaudio_while_dop_is_off", async () => {
  await reset(on("coreaudio", false));
  const out = grayModesByDevice(MODE_OPTIONS);
  assert.deepEqual(marks(optionFor(out, "sdm")), GRAYED);
});

test("test_the_sdm_mode_is_grayed_on_wasapi_while_dop_is_off", async () => {
  await reset(on("wasapi", false));
  const out = grayModesByDevice(MODE_OPTIONS);
  assert.deepEqual(marks(optionFor(out, "sdm")), GRAYED);
});

test("test_the_sdm_mode_is_not_grayed_on_coreaudio_while_dop_is_on", async () => {
  await reset(on("coreaudio", true));
  const out = grayModesByDevice(MODE_OPTIONS);
  assert.deepEqual(marks(optionFor(out, "sdm")), UNTOUCHED);
});

test("test_the_sdm_mode_is_not_grayed_on_asio_while_dop_is_off", async () => {
  // ASIO has a DSD path of its own, so its DoP switch decides nothing here.
  await reset(on("asio", false));
  const out = grayModesByDevice(MODE_OPTIONS);
  assert.deepEqual(marks(optionFor(out, "sdm")), UNTOUCHED);
});

test("test_an_sdm_mode_on_coreaudio_with_dop_off_falls_back_to_pcm", async () => {
  // Carried in from a preset: the mode the backend cannot play is corrected as
  // a staged edit, the way an unreachable rate is.
  const w = await reset(on("coreaudio", false, "sdm"));
  assert.equal(w.staged.http.mode, "pcm");
});

// --- the DoP switch is held while the mode is SDM ------------------------------

test("test_the_coreaudio_dop_switch_is_locked_while_the_mode_is_sdm", async () => {
  await reset(on("coreaudio", true, "sdm"));
  assert.equal(locked("coreaudio_dop"), true);
});

test("test_the_wasapi_dop_switch_is_locked_while_the_mode_is_sdm", async () => {
  await reset(on("wasapi", true, "sdm"));
  assert.equal(locked("wasapi_dop"), true);
});

test("test_the_coreaudio_dop_switch_is_free_while_the_mode_is_pcm", async () => {
  // The way out of the lock: off SDM, the switch is the user's again.
  await reset(on("coreaudio", true, "pcm"));
  assert.equal(locked("coreaudio_dop"), false);
});

test("test_the_coreaudio_dop_switch_is_free_while_the_mode_is_auto", async () => {
  await reset(on("coreaudio", true, "auto"));
  assert.equal(locked("coreaudio_dop"), false);
});

test("test_the_asio_dop_switch_is_free_while_the_mode_is_sdm", async () => {
  await reset(on("asio", true, "sdm"));
  assert.equal(locked("asio_dop"), false);
});

test("test_the_coreaudio_dop_switch_is_free_while_another_backend_is_selected", async () => {
  // The network backend is carrying the output, so CoreAudio's switch holds
  // nothing up.
  await reset({ ...on("coreaudio", true, "sdm"), backend: "network", netDop: true });
  assert.equal(locked("coreaudio_dop"), false);
});
