// Behavioral suite for the stage chips of components/matrix/FlowRow.js: a
// parametric EQ section carrying HQPlayer 6.3's per-section phase argument is
// a valid stage, so its chip is not marked bad.
//
// Run: node --import ./tests/js/support/vendor-resolve.js --test tests/js/components/matrix/flowrow-phase.test.js

import test from "node:test";
import assert from "node:assert/strict";

import { html } from "../../../../hqptuner/static/lib/dom.js";
import { FlowRow } from "../../../../hqptuner/static/components/matrix/FlowRow.js";
import { renderTree } from "../../support/vnodeseam.js";

/** @typedef {import("../../../../hqptuner/static/vendor/eqlab/core/matrixspec.js").PipelineRow} PipelineRow */

/**
 * Renders one FlowRow whose chain is `process`, and returns the class tokens
 * of its first stage chip, or null where no chip rendered, so a missing chip
 * never reads as one that is not bad.
 *
 * @param {string} process
 * @returns {string[] | null}
 */
function chipClasses(process) {
  /** @type {PipelineRow} */
  const row = { source: "0", gain: "0", gainunit: "dB", mixdown: "0", process };
  const { seen } = renderTree(
    html`<${FlowRow}
      row=${row}
      index=${0}
      dirty=${false}
      summing=${false}
      canRemove=${true}
      eqLoaded=${false}
      update=${() => {}}
      remove=${() => {}}
      importHere=${() => {}}
    />`,
  );
  const chip = seen.find((v) => typeof v.props.class === "string" && v.props.class.split(/\s+/).includes("mtx-stage"));
  return chip ? String(chip.props.class).split(/\s+/) : null;
}

test("test_a_section_carrying_linear_phase_is_not_marked_bad", () => {
  assert.equal(chipClasses("iir:type=peak;f=1000;q=1;g=-3;p=l")?.includes("bad"), false);
});
