// Behavioral suite for store/narrow/devicecaps.js — the half of the contract that
// MOVES a setting rather than graying one.
//
// Graying an option the user cannot click is only half the job: the setting may
// already SIT on one, carried in from a preset, from a previous device, or from
// unticking DoP on a device whose only DSD path was DoP. The store corrects it
// as an ordinary STAGED edit: its drawer marks it (store/faceplate/drawer.js),
// Discard drops it, and it is never a display-only substitution, because the editor has to show what would
// actually apply. So every case here reads the correction off the same pending
// buffer an `edit()` writes to, and every staged value is a string.
//
// Which menus gray for which capability is devicecaps.test.js; the fixtures and
// the menu-reading helpers both suites run on live in
// ../support/devicecaps-harness.js. The controls are seeded by their real
// config field names — `defaults_samplerate` and `defaults_bitrate` (the LIMIT
// slots; `samplerate` / `bitrate` are forced to 0 on every write) and `mode`.
//
// The first case pins the other direction of the same reactivity: graying
// follows STAGED values, not applied ones, so the menus
// move the moment the user stages an edit, with no apply and no change to the
// config payload.
//
// The correction is an effect, so it is triggered by seeding
// the payload and awaiting a tick, never by calling into internals.
//
// Run: node --import ./tests/js/support/vendor-resolve.js --test tests/js/store/narrow/devicecaps-fallback.test.js

import test from "node:test";
import assert from "node:assert/strict";

import { edit } from "../../../../hqptuner/static/store/actions.js";
import { grayRatesByDevice } from "../../../../hqptuner/static/store/narrow/devicecaps.js";
import {
  NET_DEVICE,
  OTHER_NET_DEVICE,
  PCM_OPTIONS,
  PCM_TO_192,
  caps,
  markedCount,
  reset,
} from "../../support/devicecaps-harness.js";

// --- graying reacts to staged values, not applied ones ------------------------

test("test_staging_a_device_change_grays_no_pcm_tier", async () => {
  // The capability describes the device the daemon has open, which is still
  // what the config payload names; the user has picked a different one. Until
  // that is applied and observed, nothing is known about its limits.
  await reset({ netDevice: NET_DEVICE, deviceCaps: caps(NET_DEVICE, PCM_TO_192, []) });
  await edit("net_device", OTHER_NET_DEVICE);
  assert.equal(markedCount(grayRatesByDevice(PCM_OPTIONS, "pcm")), 0);
});

// --- falling back off a selection the device cannot reach ---------------------

test("test_a_pcm_rate_the_device_cannot_reach_falls_back_to_its_highest_announced_tier", async () => {
  // The form says 32x on a device that tops out at 192 kHz.
  const w = await reset({ deviceCaps: caps(NET_DEVICE, PCM_TO_192, []), mode: "1", pcmRate: "1536000" });
  assert.equal(w.staged.http.defaults_samplerate, "192000");
});

test("test_an_sdm_rate_the_device_cannot_reach_falls_back_to_its_highest_announced_tier", async () => {
  const w = await reset({
    deviceCaps: caps(NET_DEVICE, PCM_TO_192, [3072000, 6144000, 12288000]),
    mode: "2",
    sdmRate: "49152000",
  });
  assert.equal(w.staged.http.defaults_bitrate, "12288000");
});

test("test_a_pcm_rate_the_device_can_reach_is_left_alone", async () => {
  // Otherwise the correction fires on every load and the staged set
  // (store/signals.js `staged`) is never empty.
  const w = await reset({ deviceCaps: caps(NET_DEVICE, PCM_TO_192, []), mode: "1", pcmRate: "96000" });
  assert.deepEqual(w.staged.http, {});
});

test("test_with_no_capability_known_an_unreachable_looking_rate_is_left_alone", async () => {
  // Unknown capability corrects nothing, exactly as it grays nothing.
  const w = await reset({ deviceCaps: null, mode: "1", pcmRate: "1536000" });
  assert.deepEqual(w.staged.http, {});
});

test("test_the_sdm_mode_is_left_alone_while_dop_still_gives_the_device_a_dsd_path", async () => {
  // First half of the DoP case: no native DSD, but DoP is on and the 176.4 kHz
  // carrier is announced, so SDM is reachable and there is nothing to correct.
  const w = await reset({ deviceCaps: caps(NET_DEVICE, PCM_TO_192, []), netDop: true, mode: "2" });
  assert.deepEqual(w.staged.http, {});
});

test("test_the_sdm_mode_falls_back_to_pcm_when_the_device_has_no_dsd_path", async () => {
  // Second half of the DoP case: DoP is off and no native DSD rate is announced, so SDM is unreachable and the mode
  // falls back to PCM, staged as the Engine's list index.
  const w = await reset({ deviceCaps: caps(NET_DEVICE, PCM_TO_192, []), netDop: false, mode: "2" });
  assert.equal(w.staged.http.mode, "1");
});

test("test_the_pcm_mode_is_never_corrected", async () => {
  // The device has no DSD path at all, which grays SDM — but PCM is what the
  // mode already sits on, and nothing about a missing DSD path makes PCM
  // unreachable.
  const w = await reset({ deviceCaps: caps(NET_DEVICE, PCM_TO_192, []), netDop: false, mode: "1" });
  assert.equal("mode" in w.staged.http, false);
});

test("test_an_sdm_rate_is_left_alone_when_the_device_can_reach_no_dsd_rate_at_all", async () => {
  // There is no reachable tier to fall back TO, so falling back onto one would
  // stage a rate the device cannot play either. The mode correction is what
  // handles this case.
  const w = await reset({
    deviceCaps: caps(NET_DEVICE, PCM_TO_192, []),
    netDop: false,
    mode: "2",
    sdmRate: "49152000",
  });
  assert.equal("defaults_bitrate" in w.staged.http, false);
});
