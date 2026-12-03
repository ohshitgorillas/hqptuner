// Rendered suite for hqptuner/static/components/faceplate/builders/StationDevice.js: the Station builder's Device step.
// The listings of the backend the copy is on, in a glass well grouped by host, an include box each; including one
// listing writes it as the station's device in the copy, including two leaves the device to the disambiguation page;
// Refresh devices runs the check and the well takes the listings the answer carries. On an NAA station the IPv6 question
// is a row under them: a pick only selects, Start runs the check whatever is playing, and a late answer writes nothing.
//
// Driven at the wire, as station-steps.test.js is: the backends and the network listings as served readings, the
// Refresh devices route on /api/station/checks. The copy is the store's `fieldOf`. Taps and changes are fired through
// the renderer's vnode seam. Every sentence asserted is read from the copy module.
//
// Run: node --import ./tests/js/support/vendor-resolve.js --test tests/js/components/faceplate-builders/station-device.test.js

import { test, beforeEach, afterEach } from "node:test";
import assert from "node:assert/strict";
import { render } from "preact-render-to-string";

import { html } from "../../../../hqptuner/static/lib/dom.js";
import { DeviceStep } from "../../../../hqptuner/static/components/faceplate/builders/StationDevice.js";
import { clearChecks } from "../../../../hqptuner/static/store/faceplate/builders/station-checks.js";
import { STATION_COPY } from "../../../../hqptuner/static/store/faceplate/builders/station-data.js";
import { DISCOVERY } from "../../../../hqptuner/static/store/schema/options.js";
import { metadata } from "../../../../hqptuner/static/store/signals.js";
import {
  bringUp,
  fieldOf,
  page,
  pick,
  setField,
} from "../../../../hqptuner/static/store/faceplate/builders/station.js";
import { elements, attr, text, hasAttr } from "../../support/markup.js";
import { renderTree } from "../../support/vnodeseam.js";
import { every, inside, first, isEl, isV, descend, fire as fireNow } from "../../support/rendered/treewalk.js";
import { fieldReading, heldReply, seedReadings, servedTrees } from "../../support/readings.js";
import { stagingWire, ok, quiesce } from "../../support/wire/wire.js";

/** @typedef {import("../../support/wheel.js").VNode} VNode */
/** @typedef {import("../../support/wire/wire.js").StagingWire} StagingWire */

/** @type {{ fetch?: unknown }} */
const env = globalThis;
const REAL_FETCH = env.fetch;

const LOADED = "Day";
const IPV6_ROUTE = "/api/station/checks/ipv6";

/** The network listings the daemon's form offers: two of one device on one host, and another host's. */
const NETWORK_LISTINGS = [
  { value: "n1", label: "studio: Holo Red: eth0" },
  { value: "n2", label: "studio: Holo Red: eth1" },
  { value: "n3", label: "den: Dac: eth0" },
];
/** What a Refresh devices answers: another host's one listing. */
const REFRESHED = [{ value: "n9", label: "loft: Naa: eth0" }];

/** The checks the wire was asked for, in arrival order. @type {string[]} */
let called = [];
/** The IPv6 check's requests in arrival order. @type {{ at: string, body: unknown }[]} */
let checks = [];
/** What the IPv6 check's route answers; a test sets it. @type {import("../../support/wire/wire.js").FakeResponse | Promise<import("../../support/wire/wire.js").FakeResponse> | undefined} */
let ipv6Answer;
/** @type {StagingWire} */
let w;

/** The network listings the daemon's form offers now; a test may empty them. */
let offered = NETWORK_LISTINGS;

/** The readings the wire serves, seeded and re-read alike. */
const served = () => ({
  active_preset: { value: LOADED, readonly: true },
  profiles: { value: { options: [{ value: "" }, { value: LOADED }] }, readonly: true },
  backend: fieldReading("network", {
    choices: [
      { value: "network", label: "Network Audio" },
      { value: "alsa", label: "ALSA" },
    ],
  }),
  net_device: fieldReading("", { choices: offered }),
});

/** The manual's paragraph for Discovery, as the metadata the page serves holds it. */
const DISCOVERY_MAN = "How the daemon finds NAAs.";

beforeEach(async () => {
  called = [];
  checks = [];
  ipv6Answer = undefined;
  metadata.value = { settings: { output: { ipv6: { label: "Discovery", tooltip: DISCOVERY_MAN } } } };
  offered = NETWORK_LISTINGS;
  bringUp.value = null;
  clearChecks();
  w = stagingWire({
    routes: (path, opts) => {
      if (path === "/api/config") return ok({ generation: 0, fields: served() });
      if (path === "/api/engine") return ok({ engine: {}, active_config: LOADED });
      if (path === "/api/station/checks/refresh-devices") {
        called.push(`${opts.method} ${path}`);
        return ok({ answer: REFRESHED, restored: null });
      }
      if (path === IPV6_ROUTE) {
        checks.push({ at: path, body: opts.body ? JSON.parse(opts.body) : null });
        return ipv6Answer;
      }
      if (path.startsWith("/api/preset/")) return ok({ name: path, config: {} });
      return servedTrees(path);
    },
  });
  await seedReadings(served(), 0);
  await pick(LOADED);
  await quiesce(w);
  setField("backend", "network");
});

afterEach(() => {
  env.fetch = REAL_FETCH;
});

/** @type {Record<string, string>} */
const ENTITY = { quot: '"', "#39": "'", lt: "<", gt: ">", amp: "&" };

/** What a reader sees inside an element, the renderer's entities decoded. @param {import("../../support/markup.js").MarkupElement | undefined} e */
const said = (e) => (e ? text(e).replace(/&(quot|#39|lt|gt|amp);/g, (_, k) => ENTITY[k]) : null);

/** One render of the step. */
const drawn = () => elements(render(html`<${DeviceStep} />`));

/** The vnodes of one render of the step. */
const seen = () => /** @type {VNode[]} */ (renderTree(html`<${DeviceStep} />`).seen);

/** The well's groups: each host's header and its rows, in document order. */
const groups = () => {
  const well = every(drawn(), "div", "dwell")[0];
  /** @type {{ host: string | null, rows: import("../../support/markup.js").MarkupElement[] }[]} */
  const out = [];
  for (const e of inside(well)) {
    if (isEl(e, "div", ["gh"])) out.push({ host: said(first(e, "span")), rows: [] });
    else if (isEl(e, "label", ["dw"])) out[out.length - 1].rows.push(e);
  }
  return out;
};

/** The include box vnode of the listing `value`. @param {string} value */
const vbox = (value) =>
  seen()
    .filter((v) => isV(v, "label", "dw") && v.props["data-v"] === value)
    .flatMap((v) => descend(v))
    .find((v) => v.type === "input");

/** Tick or untick the include box of `value`, and let the wire settle. @param {string} value @param {boolean} checked */
async function include(value, checked) {
  await fireNow(vbox(value), "onChange", { currentTarget: { checked } });
  await quiesce(w);
}

/** The values of the boxes that read ticked. */
const ticked = () =>
  every(inside(every(drawn(), "div", "dwell")[0]), "label", "dw")
    .filter((l) => hasAttr(first(l, "input"), "checked"))
    .map((l) => attr(l, "data-v"));

test("the listings sit in a glass well grouped by host, an include box each", () => {
  assert.deepEqual(
    groups().map((g) => [g.host, g.rows.map((r) => attr(r, "data-v"))]),
    [
      ["studio", ["n1", "n2"]],
      ["den", ["n3"]],
    ],
  );
});

test("a listing's name and detail are the daemon's, split as the Output drawer's picker splits them", () => {
  const row = groups()[0].rows[0];
  assert.deepEqual([said(first(row, "span", "m")), said(first(row, "span", "d"))], ["Holo Red", "eth0"]);
});

test("the listing the copy holds as its device reads ticked on opening", () => {
  setField("net_device", "n3");
  assert.deepEqual(ticked(), ["n3"]);
});

test("including one listing writes it as the station's device", async () => {
  await include("n3", true);
  assert.deepEqual([fieldOf("net_device"), ticked()], ["n3", ["n3"]]);
});

test("including two listings leaves the device as it was", async () => {
  await include("n1", true);
  await include("n2", true);
  assert.deepEqual([fieldOf("net_device"), ticked()], ["n1", ["n1", "n2"]]);
});

test("unticking one of two returns to one listing, written as the device", async () => {
  await include("n1", true);
  await include("n2", true);
  await include("n1", false);
  assert.deepEqual([fieldOf("net_device"), ticked()], ["n2", ["n2"]]);
});

test("including a listing stages nothing in the pending buffer", async () => {
  await include("n1", true);
  assert.deepEqual(w.stages, []);
});

test("Refresh devices carries no cost line and is never switched off", () => {
  const act = every(drawn(), "div", "dact")[0];
  const button = first(act, "button");
  assert.deepEqual(
    [said(button), every(inside(act), "span", "pbcap").length, hasAttr(button, "disabled")],
    [STATION_COPY.refresh, 0, false],
  );
});

test("a tap on Refresh devices calls the check once and the well takes the listings the answer carries", async () => {
  const button = seen().find((v) => isV(v, "button", "btn") && v.props["data-testid"] === "refresh-devices");
  await fireNow(button, "onClick", {});
  await quiesce(w);
  assert.deepEqual([called, groups().map((g) => g.host)], [["POST /api/station/checks/refresh-devices"], ["loft"]]);
});

/** The NAA bring-up as drawn, if open. */
const bringUpDrawn = () => every(drawn(), "div", "dbring")[0];

/** How many bring-ups one render draws. */
const bringUpCount = () => every(drawn(), "div", "dbring").length;

/**
 * The runs of one kind the bring-up's copy holds, in the order it prints them.
 *
 * @param {"code" | "href"} kind
 */
const runsOf = (kind) =>
  [
    ...STATION_COPY.bringUp.flavors,
    STATION_COPY.bringUp.tip,
    ...STATION_COPY.bringUp.commands,
    STATION_COPY.bringUp.fallback,
  ]
    .flat()
    .filter((r) => typeof r === "object" && kind in r)
    .map((r) => /** @type {Record<string, string>} */ (r)[kind]);

/** The trigger vnode that opens and closes the bring-up. */
const vtrigger = () => seen().find((v) => isV(v, "button", "seemore") && v.props["data-testid"] === "naa-bring-up");

/** Seed the daemon's form with `list` as the network listings, then show the Device step again. @param {typeof NETWORK_LISTINGS} list */
async function offering(list) {
  offered = list;
  await seedReadings(served(), 0);
}

test("the bring-up is closed while the NAA backend lists devices and no trigger is tapped", () => {
  assert.equal(bringUpCount(), 0);
});

test("the Network Audio Adapters trigger opens the bring-up in place, and tapping it again closes it", async () => {
  const label = said(every(drawn(), "button", "seemore")[0]);
  await fireNow(vtrigger(), "onClick", {});
  const open = bringUpCount() === 1;
  await fireNow(vtrigger(), "onClick", {});
  assert.deepEqual([label, open, bringUpCount()], [STATION_COPY.naaTrigger, true, 0]);
});

test("the Name step's here opens the bring-up on the Device step", () => {
  bringUp.value = true;
  assert.equal(bringUpCount(), 1);
});

test("the bring-up opens on its own when the NAA backend lists nothing, and not for ALSA", async () => {
  await offering([]);
  const network = bringUpCount();
  setField("backend", "alsa");
  assert.deepEqual([network, bringUpCount()], [1, 0]);
});

test("the bring-up that opened on its own closes when its trigger is tapped", async () => {
  await offering([]);
  await fireNow(vtrigger(), "onClick", {});
  assert.equal(bringUpCount(), 0);
});

test("the bring-up holds the wizard's text in full: its flavors, links, tip, commands and fallback", () => {
  bringUp.value = true;
  const box = bringUpDrawn();
  const body = said(box) ?? "";
  const links = every(inside(box), "a").map((a) => attr(a, "href"));
  const code = every(inside(box), "code").map(said);
  assert.deepEqual(
    [
      body.includes(STATION_COPY.bringUp.lead),
      body.includes(STATION_COPY.bringUp.refresh),
      body.includes(STATION_COPY.bringUp.critical),
      links,
      code,
    ],
    [true, true, true, runsOf("href"), runsOf("code")],
  );
});

test("Refresh devices inside the bring-up is the same check as the Device step's", async () => {
  bringUp.value = true;
  const inner = seen().find((v) => isV(v, "button", "btn") && v.props["data-testid"] === "bring-up-refresh");
  await fireNow(inner, "onClick", {});
  await quiesce(w);
  assert.deepEqual(called, ["POST /api/station/checks/refresh-devices"]);
});

test("Back in the bring-up opened on the Device step returns to the Device step with the bring-up shut", async () => {
  page.value = "device";
  await fireNow(vtrigger(), "onClick", {});
  const back = seen().find((v) => v.props?.["data-testid"] === "bring-up-back");
  await fireNow(back, "onClick", {});
  assert.deepEqual([page.value, bringUpCount()], ["device", 0]);
});

// --- the IPv6 row ---------------------------------------------------------------------------------------------------

const CHECKED = { restored: true, unrestored: [] };
const NAA = "n3";
const [IPV4, IPV6_ON] = DISCOVERY.map((o) => o.value);

/** The IPv6 row as drawn, if drawn. */
const ipv6Row = () => every(drawn(), "div", "drow").find((r) => attr(r, "data-field") === "ipv6");

/** The vnode carrying test id `tid`. @param {string} tid */
const vtest = (tid) => seen().find((v) => v.props?.["data-testid"] === tid);

/** The radio vnode of the IPv6 answer `v`. @param {string} v */
const vradio = (v) => {
  const list = seen().find((x) => isV(x, "div", "chlist") && x.props["data-ask"] === "ipv6");
  const line = descend(list).find((x) => isV(x, "div", "chline") && x.props["data-v"] === v);
  return descend(line).find((x) => isV(x, "button", "radio"));
};

/** The lines the IPv6 row prints for its check, in order. */
const printed = () => every(inside(ipv6Row()), "p", "stline").map((p) => said(p));

/** The IPv6 row's Start and Skip, as drawn. */
const startSkip = () =>
  every(inside(ipv6Row()), "button")
    .filter((b) => ["ipv6-start", "ipv6-skip"].includes(attr(b, "data-testid") ?? ""))
    .map((b) => said(b));

/** Tap a vnode and let the wire settle. @param {VNode | undefined} v */
async function tap(v) {
  await fireNow(v, "onClick", {});
  await quiesce(w);
}

/** Let the loop turn until `n` IPv6 checks have been called. @param {number} n */
async function reached(n) {
  for (let turn = 0; checks.length < n; turn += 1) {
    if (turn > 200) throw new Error(`${n} check call(s) never reached the wire; ${checks.length} did`);
    await new Promise((resolve) => setImmediate(resolve));
  }
}

/**
 * Tap Start with the check's route held, run `meanwhile`, read what the row prints while the check runs, then answer it.
 *
 * @param {unknown} answer
 * @param {() => Promise<void> | void} [meanwhile]  what the user does while the check is out
 */
async function startHeld(answer, meanwhile = () => {}) {
  const held = heldReply();
  ipv6Answer = held.reply;
  const done = fireNow(vtest("ipv6-start"), "onClick", {});
  await reached(1);
  const during = [...printed()];
  await meanwhile();
  held.answer(ok({ answer, readback: CHECKED }));
  await done;
  await quiesce(w);
  return during;
}

test("an NAA station's Device page holds the IPv6 row with the wizard's three answers and no doc sentence", () => {
  const row = ipv6Row();
  assert.deepEqual(
    [every(inside(row), "div", "chline").map((l) => attr(l, "data-v")), (said(row) ?? "").includes(DISCOVERY_MAN)],
    [["yes", "no", "unknown"], false],
  );
});

test("an ALSA station's Device page holds no IPv6 row", () => {
  setField("backend", "alsa");
  assert.equal(ipv6Row(), undefined);
});

test("Yes only selects: it shows Start and sends the daemon nothing", async () => {
  setField("net_device", NAA);
  await tap(vradio("yes"));
  assert.deepEqual(
    [
      every(inside(ipv6Row()), "div", "chline", "cur").map((l) => attr(l, "data-v")),
      printed(),
      [checks, fieldOf("net_ipv6")],
    ],
    [["yes"], [], [[], ""]],
  );
});

test("Yes shows Start alone, without the detection text, its hint or Skip", async () => {
  await tap(vradio("yes"));
  const shown = said(ipv6Row()) ?? "";
  assert.deepEqual(
    [startSkip(), shown.includes(STATION_COPY.ipv6.detect), shown.includes(STATION_COPY.ipv6.skipHint)],
    [[STATION_COPY.ipv6.start], false, false],
  );
});

test("Start after Yes runs the IPv6 check on the copy's NAA, printing the wizard's line before the verdict", async () => {
  setField("net_device", NAA);
  await tap(vradio("yes"));
  const during = await startHeld(true);
  assert.deepEqual(
    [checks, during, printed(), fieldOf("net_ipv6")],
    [
      [{ at: IPV6_ROUTE, body: { naa: NAA } }],
      [STATION_COPY.ipv6.yesRunning],
      [STATION_COPY.ipv6.yesRunning, STATION_COPY.ipv6.yesGot],
      IPV6_ON,
    ],
  );
});

test("Start after Yes keeps IPv4 and prints the wizard's failure line when the NAA does not stay listed", async () => {
  setField("net_device", NAA);
  setField("net_ipv6", IPV4);
  await tap(vradio("yes"));
  await startHeld(false);
  assert.deepEqual([printed().at(-1), fieldOf("net_ipv6")], [STATION_COPY.ipv6.yesFailed, IPV4]);
});

test("I don't know shows the wizard's explanation with Start and Skip, and runs nothing until Start", async () => {
  await tap(vradio("unknown"));
  const shown = said(first(ipv6Row(), "div", "stdetect")) ?? "";
  assert.deepEqual(
    [shown.includes(STATION_COPY.ipv6.detect), shown.includes(STATION_COPY.ipv6.skipHint), startSkip(), checks],
    [true, true, [STATION_COPY.ipv6.start, STATION_COPY.ipv6.skip], []],
  );
});

test("Start prints the wizard's running lines, then its verdict and no cost line, and a kept verdict writes IPv6 on", async () => {
  setField("net_device", NAA);
  await tap(vradio("unknown"));
  const during = await startHeld(true);
  assert.deepEqual(
    [during, printed(), every(inside(ipv6Row()), "p", "stcost").length, fieldOf("net_ipv6")],
    [STATION_COPY.ipv6.running, [...STATION_COPY.ipv6.running, STATION_COPY.ipv6.confirmed], 0, IPV6_ON],
  );
});

test("Start with the NAA not staying listed prints the wizard's failure line and leaves IPv4", async () => {
  setField("net_device", NAA);
  await tap(vradio("unknown"));
  await startHeld(false);
  assert.deepEqual([printed().at(-1), fieldOf("net_ipv6")], [STATION_COPY.ipv6.failed, IPV4]);
});

test("No and Skip keep IPv4 without calling the check", async () => {
  setField("net_ipv6", IPV6_ON);
  await tap(vradio("no"));
  const afterNo = fieldOf("net_ipv6");
  setField("net_ipv6", IPV6_ON);
  await tap(vradio("unknown"));
  await tap(vtest("ipv6-skip"));
  assert.deepEqual([afterNo, fieldOf("net_ipv6"), checks], [IPV4, IPV4, []]);
});

test("an IPv6 answer that lands after No was picked leaves IPv4", async () => {
  setField("net_device", NAA);
  await tap(vradio("yes"));
  await startHeld(true, () => fireNow(vradio("no"), "onClick", {}));
  assert.equal(fieldOf("net_ipv6"), IPV4);
});
