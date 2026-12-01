// Behavioral suite for hqptuner/static/model/builders/station.js: the Station builder's walk, each decision a value in
// and a value out. The ten steps in the spec's order, which of them skip for a backend and a count of listings
// included, and where Next and Back land over that skip rule.
//
// Run: node --import ./tests/js/support/vendor-resolve.js --test tests/js/model/builders/station.test.js

import test from "node:test";
import assert from "node:assert/strict";

import { OVERVIEW } from "../../../../hqptuner/static/model/builders/builder.js";
import {
  STEP_IDS,
  isSkipped,
  nextOf,
  backOf,
  DISAMBIGUATION,
  nextAround,
  backAround,
  limitsOf,
  volumeAnswers,
  hardwareAnswers,
  announcedLimits,
  onUsbOrI2s,
  openedAsks,
  volumeModeOf,
} from "../../../../hqptuner/static/model/builders/station.js";
import { DSD_RATES, ISO_LEVELS, PCM_RATES } from "../../../../hqptuner/static/store/schema/options.js";

/** The walk as the spec lists it. */
const SPEC_ORDER = ["name", "backend", "device", "ipv6", "connection", "usb", "rates", "bits", "volume", "hardware"];

/**
 * A walk's facts: whether the backend is the network one, how many listings are included and the Connection answer.
 *
 * @param {boolean} network
 * @param {number} listed
 * @param {string} [connection]  the Connection answer, none while unanswered
 */
const facts = (network, listed, connection = "") => ({ network, listed, connection });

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

test("USB listings also skips for a coax or Toslink Connection and still needs two listings for USB or no answer", () => {
  const rows = ["", "usb", "coax", "toslink"].map((c) => [
    c,
    isSkipped("usb", facts(false, 2, c)),
    isSkipped("usb", facts(false, 1, c)),
  ]);
  assert.deepEqual(rows, [
    ["", false, true],
    ["usb", false, true],
    ["coax", true, true],
    ["toslink", true, true],
  ]);
});

test("no other step skips, for any backend, count or Connection answer", () => {
  const others = SPEC_ORDER.filter((id) => id !== "ipv6" && id !== "usb");
  const skipping = others.filter((id) =>
    [true, false].some((network) =>
      [0, 1, 2].some((n) => ["", "usb", "coax", "toslink"].some((c) => isSkipped(id, facts(network, n, c)))),
    ),
  );
  assert.deepEqual(skipping, []);
});

test("Next from Device over a skipped IPv6 and USB lands on Connection", () => {
  assert.equal(nextOf("device", facts(false, 1)), "connection");
});

test("Next from Device lands on IPv6 for a network backend and on Connection otherwise, two listings or not", () => {
  assert.deepEqual([nextOf("device", facts(true, 1)), nextOf("device", facts(false, 2))], ["ipv6", "connection"]);
});

test("Next from Connection lands on USB listings when two apply and on Rates over a coax or Toslink answer", () => {
  assert.deepEqual(
    [
      nextOf("connection", facts(false, 2, "usb")),
      nextOf("connection", facts(false, 2, "coax")),
      nextOf("connection", facts(false, 1)),
    ],
    ["usb", "rates", "rates"],
  );
});

test("Back from Rates stops at USB listings when two apply and steps back to Connection over a coax or Toslink answer", () => {
  assert.deepEqual(
    [
      backOf("rates", facts(false, 2, "usb")),
      backOf("rates", facts(false, 2, "toslink")),
      backOf("rates", facts(false, 1)),
    ],
    ["usb", "connection", "connection"],
  );
});

test("Back from Connection steps over a skipped IPv6 to Device and lands on IPv6 for the network backend", () => {
  assert.deepEqual([backOf("connection", facts(false, 1)), backOf("connection", facts(true, 1))], ["device", "ipv6"]);
});

test("Next from the last step and Back from the first both land on the Overview", () => {
  assert.deepEqual([nextOf("hardware", facts(true, 2)), backOf("name", facts(true, 2))], [OVERVIEW, OVERVIEW]);
});

/**
 * The listings the disambiguation page asks about: how many are included and whether its check has run on them.
 *
 * @param {number} listed
 * @param {boolean} ran
 */
const pair = (listed, ran) => ({ listed, ran });

test("Next from Device reaches the disambiguation page only with two listings included and its check not run", () => {
  assert.deepEqual(
    [nextAround("device", pair(2, false)), nextAround("device", pair(1, false)), nextAround("device", pair(2, true))],
    [DISAMBIGUATION, "connection", "connection"],
  );
});

test("from the disambiguation page Back lands on Device and Next on Connection", () => {
  assert.deepEqual(
    [backAround(DISAMBIGUATION, pair(2, false)), nextAround(DISAMBIGUATION, pair(2, false))],
    ["device", "connection"],
  );
});

test("Back from Connection retraces the disambiguation page while it applies, else lands on Device", () => {
  assert.deepEqual(
    [
      backAround("connection", pair(2, false)),
      backAround("connection", pair(1, false)),
      backAround("connection", pair(2, true)),
    ],
    [DISAMBIGUATION, "device", "device"],
  );
});

/** The dial's two menus, as the menu values the dial lists. */
const TIERS = { pcm: PCM_RATES.map((o) => o.value), sdm: DSD_RATES.map((o) => o.value) };

/** What a device announces, in integer Hz: both members of each tier it can carry. */
const ANNOUNCED = {
  pcm_rates: [44100, 48000, 88200, 96000, 176400, 192000, 352800],
  dsd_rates: [2822400, 3072000, 5644800, 6144000],
};

test("coax fixes 4x PCM and DSD64, and Toslink fixes 2x PCM and no DSD", () => {
  assert.deepEqual(
    [limitsOf("coax", TIERS), limitsOf("toslink", TIERS)],
    [
      { pcm: 4 * 48000, sdm: 64 * 48000 },
      { pcm: 2 * 48000, sdm: 0 },
    ],
  );
});

test("USB or I2S fixes the highest tier of each band the device announced, either member of a tier counting", () => {
  assert.deepEqual(limitsOf("usb", TIERS, ANNOUNCED), { pcm: 8 * 48000, sdm: 128 * 48000 });
});

test("a device announcing no DSD carries none, unless DoP rides on a PCM carrier the device announced", () => {
  const caps = { pcm_rates: ANNOUNCED.pcm_rates, dsd_rates: [] };
  assert.deepEqual(
    [limitsOf("usb", TIERS, caps), limitsOf("usb", TIERS, caps, true)],
    [
      { pcm: 8 * 48000, sdm: 0 },
      { pcm: 8 * 48000, sdm: 128 * 48000 },
    ],
  );
});

test("USB or I2S with nothing announced fixes nothing, so the dial stays whole", () => {
  assert.deepEqual(limitsOf("usb", TIERS, null), {});
});

/** Auto headroom's three values as the daemon's file writes them: off, -3 dB, -6 dB. */
const LEVELS = ISO_LEVELS.map((o) => o.value);

test("Yes to the daemon's volume control: fixed volume off, range -60 to -3 dB, startup -40 dB", () => {
  assert.deepEqual(volumeAnswers("yes", false, LEVELS), {
    fixed_volume_enabled: "0",
    volume_fixed: "0",
    volume_min: "-60",
    volume_max: "-3",
    defaults_volume: "-40",
  });
});

test("No sets fixed volume Auto at -6 dB headroom for heavily clipped material and at -3 dB otherwise", () => {
  assert.deepEqual(
    [volumeAnswers("no", true, LEVELS), volumeAnswers("no", false, LEVELS)],
    [
      { fixed_volume_enabled: "0", volume_fixed: "2" },
      { fixed_volume_enabled: "0", volume_fixed: "1" },
    ],
  );
});

/** Wizard section 4's table: each hardware answer and the engine attributes it resolves to, E-cores per the CPU. */
/** @type {[string, Omit<import("../../../../hqptuner/static/model/builders/station.js").HardwareChoice, "ecores">, Record<string, string>][]} */
const HARDWARE_TABLE = [
  [
    "two GPUs",
    { gpu: true, cards: { convolution: "1", resampling: "0" }, power: "" },
    { cuda: "1", cuda_dev: "0", cuda_cdev: "1" },
  ],
  ["one GPU, don't bother", { gpu: true, cards: null, power: "none" }, { cuda: "0" }],
  ["one GPU, low", { gpu: true, cards: null, power: "low" }, { cuda: "convolution" }],
  ["one GPU, moderate to high", { gpu: true, cards: null, power: "high" }, { cuda: "1" }],
  ["no GPU", { gpu: false, cards: null, power: "" }, { cuda: "0" }],
];

/** The CPU's E-cores and the E-core allocation each row takes with them. @type {[boolean, string][]} */
const CPUS = [
  [true, "pool"],
  [false, "default"],
];

for (const [row, answer, expected] of HARDWARE_TABLE) {
  for (const [ecores, value] of CPUS) {
    test(`${row} with${ecores ? "" : "out"} E-cores resolves to multicore on, E-core DSP ${ecores ? "on" : "off"}`, () => {
      assert.deepEqual(hardwareAnswers({ ...answer, ecores }), { multicore: "1", ecores: value, ...expected });
    });
  }
}

/** The device the announcement tests ask about, and an announcement of the PCM `rates` under `name`. */
const BOX = "naa.local/Dac";
const announced = (/** @type {string} */ name, /** @type {number[]} */ rates) => ({
  device: name,
  pcm_rates: rates,
  dsd_rates: [],
});

test("a device announcing a PCM rate above 4x is on USB or I2S, only when the announcement names that device", () => {
  assert.deepEqual(
    [
      onUsbOrI2s(announced(BOX, [44100, 48000, 352800]), BOX),
      onUsbOrI2s(announced(BOX, [44100, 48000, 176400, 192000]), BOX),
      onUsbOrI2s(announced("naa.local/Other", [352800]), BOX),
      onUsbOrI2s(null, BOX),
      onUsbOrI2s(announced(BOX, [352800]), ""),
    ],
    [true, false, false, false, false],
  );
});

test("a device on USB or I2S takes its limits from the announcement that names it, and no other device does", () => {
  const tiers = { pcm: PCM_RATES.map((o) => o.value), sdm: DSD_RATES.map((o) => o.value) };
  const caps = { ...announced(BOX, [44100, 48000, 352800]), dsd_rates: [6144000] };
  assert.deepEqual(
    [
      announcedLimits(caps, BOX, tiers, false),
      announcedLimits({ ...caps, device: "naa.local/Other" }, BOX, tiers, false),
      announcedLimits(announced(BOX, [44100, 48000, 192000]), BOX, tiers, false),
      announcedLimits(null, BOX, tiers, false),
    ],
    [limitsOf("usb", tiers, caps, false), null, null, null],
  );
});

test("a copy's Fixed volume mode is read by the daemon's rule over the two settings, and is empty while it holds neither", () => {
  /** The rule as the drawers hold it, over a getter: Auto headroom wins, then the manual level, else off. @param {(key: string) => string} get */
  const rule = (get) => (get("optimal_iso") !== "0" ? "auto" : get("fixed_volume_enabled") === "1" ? "manual" : "off");
  const modeOf = (/** @type {Record<string, string>} */ copy) => volumeModeOf((key) => copy[key] ?? "", rule);
  assert.deepEqual(
    [
      modeOf({}),
      modeOf({ fixed_volume_enabled: "0", volume_fixed: "0" }),
      modeOf({ fixed_volume_enabled: "1", volume_fixed: "0" }),
      modeOf({ fixed_volume_enabled: "0", volume_fixed: "2" }),
    ],
    ["", "off", "manual", "auto"],
  );
});

/** The values the opened answers compare against: the Discovery pair. */
const DISCOVERY_PAIR = { ipv4: "0", ipv6: "1" };

test("a station's Fixed volume mode lights Volume: adjustable only with Fixed volume off", () => {
  const lit = ["off", "auto", "manual", ""].map(
    (mode) => openedAsks({ mode, discovery: "", running: {} }, DISCOVERY_PAIR).volume,
  );
  assert.deepEqual(lit, ["yes", "no", "no", undefined]);
});

test("a station's IPv6 setting lights IPv6: the IPv6 value is Yes and IPv4 is No, anything else lights nothing", () => {
  const lit = ["1", "0", "", "2"].map(
    (discovery) => openedAsks({ mode: "", discovery, running: {} }, DISCOVERY_PAIR).ipv6,
  );
  assert.deepEqual(lit, ["yes", "no", undefined, undefined]);
});

test("what the engine runs lights the GPU and E-core questions, and a run holding neither lights neither", () => {
  const asks = (/** @type {Record<string, string>} */ running) =>
    openedAsks({ mode: "", discovery: "", running }, DISCOVERY_PAIR);
  assert.deepEqual(
    [
      asks({ cuda: "convolution", ecores: "pool" }),
      asks({ cuda: "0", ecores: "default" }),
      asks({ cuda: "1", ecores: "filter" }),
      asks({}),
    ],
    [{ gpu: "yes", ecores: "yes" }, { gpu: "no", ecores: "no" }, { gpu: "yes", ecores: "yes" }, {}],
  );
});
