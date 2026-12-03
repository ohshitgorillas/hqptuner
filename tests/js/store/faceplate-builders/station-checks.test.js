// Behavioral suite for hqptuner/static/store/faceplate/builders/station-checks.js: the Station builder's checks run when
// tapped. A tap calls the check's route once, whatever is playing and whether or not another check runs; while it runs
// its state names the running lines the wizard prints, when the answer lands the verdict with the server's readback
// beside it, and a refused call ends in a failure that says why. The store writes nothing into the builder's copy. The
// Device step includes at most two listings, the latest two ticked.
//
// The wire is the seam: each check is a POST under /api/station/checks, recorded on `posts` with its body. The lines
// asserted are read from the copy module.
//
// Run: node --import ./tests/js/support/vendor-resolve.js --test tests/js/store/faceplate-builders/station-checks.test.js

import { test, beforeEach, afterEach } from "node:test";
import assert from "node:assert/strict";

import { STATION_COPY } from "../../../../hqptuner/static/store/faceplate/builders/station-data.js";
import { answers, copy, included, setField } from "../../../../hqptuner/static/store/faceplate/builders/station.js";
import {
  checkOf,
  clearChecks,
  include,
  runCheck,
  wellView,
} from "../../../../hqptuner/static/store/faceplate/builders/station-checks.js";
import { fieldReading, heldReply, seedReadings } from "../../support/readings.js";
import { stagingWire, ok, bad } from "../../support/wire/wire.js";

/** @typedef {import("../../support/wire/wire.js").FakeRequest} FakeRequest */

/** @type {{ fetch?: unknown }} */
const env = globalThis;
const REAL_FETCH = env.fetch;

const CHECKED = { restored: true, unrestored: [] };
const LISTINGS = [{ value: "naa: Dac", label: "naa: Dac" }];

/** What each route answers; a test sets it. @type {Record<string, import("../../support/wire/wire.js").FakeResponse | Promise<import("../../support/wire/wire.js").FakeResponse>>} */
let answered = {};
/** The checks' requests in arrival order. @type {{ at: string, body: unknown }[]} */
let posts = [];

beforeEach(() => {
  posts = [];
  answered = {
    "/api/station/checks/refresh-devices": ok({ answer: LISTINGS, restored: null }),
    "/api/station/checks/ipv6": ok({ answer: true, readback: CHECKED }),
    "/api/station/checks/usb-listings": ok({ answer: { device: "a" }, restored: null }),
    "/api/station/checks/connection": ok({ answer: null, readback: CHECKED }),
  };
  stagingWire({
    routes: (path, opts) => {
      if (!path.startsWith("/api/station/checks/")) return undefined;
      posts.push({ at: `${opts.method} ${path}`, body: opts.body ? JSON.parse(opts.body) : null });
      return answered[path];
    },
  });
});

/**
 * Let the loop turn until `n` checks have been called.
 *
 * @param {number} n
 */
async function reached(n) {
  while (posts.length < n) await new Promise((resolve) => setImmediate(resolve));
}

afterEach(() => {
  env.fetch = REAL_FETCH;
});

test("a tap calls the check's route once, with what the check is asked", async () => {
  await runCheck("refresh");
  await runCheck("ipv6", { naa: "naa: Dac" });
  await runCheck("usb", { backend: "network", first: "a", second: "b" });
  await runCheck("connection", { backend: "alsa", device: "hw:1" });
  assert.deepEqual(posts, [
    { at: "POST /api/station/checks/refresh-devices", body: null },
    { at: "POST /api/station/checks/ipv6", body: { naa: "naa: Dac" } },
    { at: "POST /api/station/checks/usb-listings", body: { backend: "network", first: "a", second: "b" } },
    { at: "POST /api/station/checks/connection", body: { backend: "alsa", device: "hw:1" } },
  ]);
});

test("a check names its running lines while it runs, then its verdict and the server's readback", async () => {
  const held = heldReply();
  answered["/api/station/checks/ipv6"] = held.reply;
  const run = runCheck("ipv6", { naa: "naa: Dac" });
  await reached(1);
  const running = checkOf("ipv6");
  held.answer(ok({ answer: true, readback: CHECKED }));
  await run;
  const done = checkOf("ipv6");
  assert.deepEqual(
    [running.phase, running.lines, done.phase, done.verdict, done.readback],
    ["running", STATION_COPY.ipv6.running, "done", STATION_COPY.ipv6.confirmed, CHECKED],
  );
});

test("the IPv6 verdict is the wizard's failure line when the NAA does not stay listed", async () => {
  answered["/api/station/checks/ipv6"] = ok({ answer: false, readback: CHECKED });
  await runCheck("ipv6", { naa: "naa: Dac" });
  assert.equal(checkOf("ipv6").verdict, STATION_COPY.ipv6.failed);
});

test("the USB verdict names the listing that went, or the wizard's failure line for the reason given", async () => {
  await runCheck("usb", { backend: "network", first: "a", second: "b" });
  const found = checkOf("usb");
  answered["/api/station/checks/usb-listings"] = ok({ answer: { reason: "both listings are gone" }, restored: null });
  await runCheck("usb", { backend: "network", first: "a", second: "b" });
  assert.deepEqual(
    [found.verdict, found.answer, checkOf("usb").verdict],
    [STATION_COPY.usb.found, { device: "a" }, STATION_COPY.usb.failed(STATION_COPY.usb.bothGone)],
  );
});

test("Refresh devices carries the listings the answer holds, and the restored report beside them", async () => {
  await runCheck("refresh");
  assert.deepEqual([checkOf("refresh").answer, checkOf("refresh").phase], [LISTINGS, "done"]);
});

test("a refused call ends in a failure that says why, and a later tap runs again", async () => {
  answered["/api/station/checks/connection"] = bad(502, "The daemon did not answer.");
  await runCheck("connection", { backend: "alsa", device: "hw:1" });
  const failed = checkOf("connection");
  answered["/api/station/checks/connection"] = ok({ answer: null, readback: CHECKED });
  await runCheck("connection", { backend: "alsa", device: "hw:1" });
  assert.deepEqual(
    [failed.phase, failed.why, checkOf("connection").phase, posts.length],
    ["failed", "The daemon did not answer.", "done", 2],
  );
});

test("a check is never held for another running: each tap calls its route", async () => {
  const held = heldReply();
  answered["/api/station/checks/connection"] = held.reply;
  const first = runCheck("connection", { backend: "alsa", device: "hw:1" });
  const second = runCheck("connection", { backend: "alsa", device: "hw:1" });
  await reached(2);
  held.answer(ok({ answer: null, readback: CHECKED }));
  await Promise.all([first, second]);
  assert.equal(posts.length, 2);
});

test("a check writes nothing into the builder's copy", async () => {
  const before = [answers.value, copy.value];
  await runCheck("ipv6", { naa: "naa: Dac" });
  await runCheck("usb", { backend: "network", first: "a", second: "b" });
  assert.deepEqual([answers.value, copy.value], before);
});

test("clearing the checks drops an answer still out: it settles as superseded and the check reads idle", async () => {
  const held = heldReply();
  answered["/api/station/checks/connection"] = held.reply;
  const out = runCheck("connection", { backend: "alsa", device: "hw:1" });
  await reached(1);
  clearChecks();
  held.answer(ok({ answer: null, readback: CHECKED }));
  assert.deepEqual([await out, checkOf("connection").phase], [false, "idle"]);
});

test("ticking a third listing unticks the earliest, so the latest two stay included", () => {
  setField("backend", "alsa");
  for (const listing of ["hw:1", "hw:2", "hw:3"]) include(listing, true);
  assert.deepEqual(included.value, ["hw:2", "hw:3"]);
});

test("a CoreAudio or WASAPI station lists that backend's devices, and its include box writes that backend's device", async () => {
  await seedReadings({
    alsa_device: fieldReading("", { choices: [{ value: "hw:1", label: "USB Audio: Dac One" }] }),
    coreaudio_device: fieldReading("", { choices: [{ value: "3", label: "Dac Two" }] }),
    wasapi_device: fieldReading("", { choices: [{ value: "w1", label: "Dac Three" }] }),
  });
  const seen = ["coreaudio", "wasapi"].map((backend) => {
    setField("backend", backend);
    const listed = wellView().flatMap((g) => g.rows.map((r) => r.value));
    include(listed[0], true);
    return [listed, answers.value[`${backend}_device`]];
  });
  assert.deepEqual(seen, [
    [["3"], "3"],
    [["w1"], "w1"],
  ]);
});
