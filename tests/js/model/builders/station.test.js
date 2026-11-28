// Behavioral suite for hqptuner/static/model/builders/station.js: the Station builder's walk, each decision a value in
// and a value out. The ten steps in the spec's order, which of them skip for a backend and a count of listings
// included, and where Next and Back land over that skip rule.
//
// Run: node --import ./tests/js/support/vendor-resolve.js --test tests/js/model/builders/station.test.js

import test from "node:test";
import assert from "node:assert/strict";

import { OVERVIEW } from "../../../../hqptuner/static/model/builders/builder.js";
import { STEP_IDS, isSkipped, nextOf, backOf } from "../../../../hqptuner/static/model/builders/station.js";

/** The walk as the spec lists it. */
const SPEC_ORDER = ["name", "backend", "device", "ipv6", "usb", "connection", "rates", "bits", "volume", "hardware"];

/**
 * A walk's facts: whether the backend is the network one and how many listings are included.
 *
 * @param {boolean} network
 * @param {number} listed
 */
const facts = (network, listed) => ({ network, listed });

test("the walk lists the ten steps in the spec's order", () => {
  assert.deepEqual(STEP_IDS, SPEC_ORDER);
});

test("IPv6 skips unless the backend is the network one, whatever is included", () => {
  const rows = [true, false].flatMap((network) =>
    [0, 1, 2].map((n) => [network, n, isSkipped("ipv6", facts(network, n))]),
  );
  assert.deepEqual(rows, [
    [true, 0, false],
    [true, 1, false],
    [true, 2, false],
    [false, 0, true],
    [false, 1, true],
    [false, 2, true],
  ]);
});

test("USB listings skips unless exactly two listings are included, whatever the backend", () => {
  const rows = [0, 1, 2, 3].map((n) => [n, isSkipped("usb", facts(false, n)), isSkipped("usb", facts(true, n))]);
  assert.deepEqual(rows, [
    [0, true, true],
    [1, true, true],
    [2, false, false],
    [3, true, true],
  ]);
});

test("no other step skips, for any backend or count", () => {
  const others = SPEC_ORDER.filter((id) => id !== "ipv6" && id !== "usb");
  const skipping = others.filter((id) =>
    [true, false].some((network) => [0, 1, 2].some((n) => isSkipped(id, facts(network, n)))),
  );
  assert.deepEqual(skipping, []);
});

test("Next from Device over a skipped IPv6 and USB lands on Connection", () => {
  assert.equal(nextOf("device", facts(false, 1)), "connection");
});

test("Next from Device lands on IPv6 for a network backend and on USB listings for two included", () => {
  assert.deepEqual([nextOf("device", facts(true, 1)), nextOf("device", facts(false, 2))], ["ipv6", "usb"]);
});

test("Back from Connection steps over a skipped IPv6 and USB to Device, and stops at USB listings when two apply", () => {
  assert.deepEqual([backOf("connection", facts(false, 1)), backOf("connection", facts(false, 2))], ["device", "usb"]);
});

test("Next from the last step and Back from the first both land on the Overview", () => {
  assert.deepEqual([nextOf("hardware", facts(true, 2)), backOf("name", facts(true, 2))], [OVERVIEW, OVERVIEW]);
});
