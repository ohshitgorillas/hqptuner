// Rendered suite for hqptuner/static/components/faceplate/builders/StationHardware.js: the Station builder's Hardware step.
// It asks the wizard's questions (GPUs, E-cores, for two GPUs the card each job takes, for one its power), resolves the
// answers to the engine attributes wizard section 4 gives, puts them in the copy's Hardware answers and shows the result
// in the labels Settings' Hardware acceleration uses. For two GPUs the user chooses which card takes convolution and
// which takes resampling; the step never assigns them. Nothing reaches the shared pending buffer.
//
// Driven at the wire, as station-steps.test.js is; taps are fired through the vnode seam. Every sentence asserted is read
// from the copy module, never retyped, except Settings' own labels, which are what the step must match.
//
// Run: node --import ./tests/js/support/vendor-resolve.js --test tests/js/components/faceplate-builders/station-hardware.test.js

import { test, beforeEach, afterEach } from "node:test";
import assert from "node:assert/strict";
import { render } from "preact-render-to-string";

import { html } from "../../../../hqptuner/static/lib/dom.js";
import { HARDWARE_WORDS } from "../../../../hqptuner/static/components/faceplate/builders/StationHardware.js";
import { StepPage } from "../../../../hqptuner/static/components/faceplate/builders/StationSteps.js";
import { STATION_COPY } from "../../../../hqptuner/static/store/faceplate/builders/station-data.js";
import { schema } from "../../../../hqptuner/static/store/schema.js";
import { dirty, hardware, page, pick } from "../../../../hqptuner/static/store/faceplate/builders/station.js";
import { elements, attr, text } from "../../support/markup.js";
import { renderTree } from "../../support/vnodeseam.js";
import { every, inside, isV, descend, fire } from "../../support/rendered/treewalk.js";
import { stagingWire, ok, quiesce } from "../../support/wire/wire.js";

/** @type {{ fetch?: unknown }} */
const env = globalThis;
const REAL_FETCH = env.fetch;

/** What the running engine holds of the attributes before any answer. */
const RUNNING = { cuda: "0", multicore: "auto", ecores: "default", cuda_dev: "-1", cuda_cdev: "-1" };

/** @type {import("../../support/wire/wire.js").StagingWire} */
let wire;

beforeEach(async () => {
  wire = stagingWire({
    routes: (path) =>
      ok(path === "/api/engine" ? { engine: RUNNING, active_config: "Day" } : { name: path, config: {} }),
  });
  await pick("Day");
  await quiesce(wire);
  page.value = "hardware";
});

afterEach(() => {
  env.fetch = REAL_FETCH;
});

/** The step's vnodes in one render. */
const nodes = () =>
  /** @type {import("../../support/wheel.js").VNode[]} */ (renderTree(html`<${StepPage} id="hardware" />`).seen);

/** The step's elements. */
const markup = () => elements(render(html`<${StepPage} id="hardware" />`));

/** The vnode of the box named `name`. @param {string} name */
const boxNamed = (name) => nodes().find((v) => v.props?.["aria-label"] === name);

/** Tick or untick the box named `name`. @param {string} name @param {boolean} checked */
const tick = (name, checked) => fire(boxNamed(name), "onChange", { currentTarget: { checked } });

/** Type `value` into the box named `name`. @param {string} name @param {string} value */
const type = (name, value) => fire(boxNamed(name), "onChange", { currentTarget: { value } });

/** The radio of one GPU's rating `i`. @param {number} i */
const rate = (i) => {
  const line = nodes().filter((v) => isV(v, "div", "chline"))[i];
  return fire(
    descend(line).find((v) => isV(v, "button", "radio")),
    "onClick",
    {},
  );
};

/** The result's lines as the step prints them: the setting, its wire value, and whether the line names it as Settings does. */
const result = () =>
  every(markup(), "ul", "stblock").flatMap((u) =>
    every(inside(u), "li").map((l) => {
      const key = attr(l, "data-k") ?? "";
      return [key, attr(l, "data-v"), key in schema ? text(l).startsWith(schema[key].label) : true];
    }),
  );

const [GPU, ECORES] = STATION_COPY.hardware.has;
const { convolution: CONVOLUTION, resampling: RESAMPLING } = HARDWARE_WORDS;

test("the step asks the wizard's two hardware questions, and the cards and rating only once a GPU is ticked", async () => {
  const before = every(markup(), "input").map((e) => attr(e, "aria-label"));
  await tick(GPU, true);
  const after = every(markup(), "input").map((e) => attr(e, "aria-label"));
  assert.deepEqual(
    [before, after],
    [
      [GPU, ECORES],
      [GPU, ECORES, CONVOLUTION, RESAMPLING],
    ],
  );
});

test("no GPU resolves to CUDA off and multicore on, E-core DSP following the CPU, shown in Settings' labels", async () => {
  await tick(GPU, false);
  await tick(ECORES, true);
  assert.deepEqual(
    [hardware.value, result()],
    [
      { ...RUNNING, cuda: "0", multicore: "1", ecores: "pool" },
      [
        ["multicore", "1", true],
        ["ecores", "pool", true],
        ["cuda", "0", true],
      ],
    ],
  );
});

test("one GPU is rated by its power, and the rating sets CUDA offload", async () => {
  await tick(GPU, true);
  await tick(ECORES, false);
  const lines = every(markup(), "span", "chn").map((e) => text(e));
  await rate(2);
  assert.deepEqual(
    [lines, hardware.value.cuda, result()],
    [
      STATION_COPY.hardware.powerAnswers,
      "1",
      [
        ["multicore", "1", true],
        ["ecores", "default", true],
        ["cuda", "1", true],
      ],
    ],
  );
});

test("two GPUs: the user's card for each job is written, never one the step picked, beside the owner's guidance", async () => {
  await tick(GPU, true);
  await type(CONVOLUTION, "1");
  const half = hardware.value.cuda_cdev;
  await type(RESAMPLING, "0");
  assert.deepEqual(
    [half, [hardware.value.cuda, hardware.value.cuda_dev, hardware.value.cuda_cdev], result().at(-1)],
    [RUNNING.cuda_cdev, ["1", "0", "1"], ["cudadevs", "0,1", true]],
  );
});

test("the answers are the builder's and the machine's: nothing is staged, the copy reads dirty, and the step says so", async () => {
  await tick(GPU, false);
  assert.deepEqual(
    [wire.stages, dirty.value, text(/** @type {never} */ (every(markup(), "p", "stinstr")[0]))],
    [[], true, HARDWARE_WORDS.machine],
  );
});
