// Behavioral suite for the IIR stage editor's phase control in
// components/matrix/StageEditor.js: the per-section `p` argument HQPlayer 6.3
// takes on a parametric EQ section (`p=l` linear, `p=m` minimum, absent for the
// default) is set, changed and cleared through the select offering those wire
// values, and the edited chain reaches `replaceStages`.
//
// The select is found by the wire values it offers, never by its label or its
// option text (docs/testing.md rule 9).
//
// Run: node --test --import ./tests/js/support/vendor-resolve.js tests/js/components/matrix/stageeditor-phase.test.js

import test from "node:test";
import assert from "node:assert/strict";

import { html } from "../../../../hqptuner/static/lib/dom.js";
import { StageEditor, setSelected } from "../../../../hqptuner/static/components/matrix/StageEditor.js";
import { parseProcess, serializeProcess } from "../../../../hqptuner/static/vendor/eqlab/core/matrixspec.js";
import { renderTree } from "../../support/vnodeseam.js";

/** @typedef {import("../../../../hqptuner/static/vendor/eqlab/core/matrixspec.js").MatrixStage} MatrixStage */
/** @typedef {import("../../support/wheel.js").VNode} VNode */

/** @param {VNode} v */
const isPhasePicker = (v) =>
  v.type === "select" && [v.props.children].flat(2).some((o) => /** @type {VNode | null} */ (o)?.props?.value === "l");

/**
 * The chain the editor hands `replaceStages` after the phase select, docked on
 * the one stage of `process`, changes to `value`. A missing select throws
 * rather than reading as a no-op.
 *
 * @param {string} process
 * @param {string} value
 * @returns {string}
 */
function choosePhase(process, value) {
  setSelected(null);
  /** @type {string[]} */
  const replaced = [];
  const replaceStages = (/** @type {MatrixStage[]} */ next) => replaced.push(serializeProcess(next));
  const tree = html`<${StageEditor} stages=${parseProcess(process)} stageIndex=${0} replaceStages=${replaceStages} />`;
  const handler = renderTree(tree).seen.find(isPhasePicker)?.props.onChange;
  if (typeof handler !== "function") throw new Error("no phase select rendered");
  handler({ target: { value } });
  return replaced.join(" | ");
}

test("test_choosing_linear_phase_sets_p_on_a_section_without_it", () => {
  assert.equal(choosePhase("iir:type=peak;f=1000;q=1;g=-3", "l"), "iir:type=peak;f=1000;q=1;g=-3;p=l");
});

test("test_choosing_minimum_phase_changes_p_from_linear", () => {
  assert.equal(choosePhase("iir:type=peak;f=1000;q=1;g=-3;p=l", "m"), "iir:type=peak;f=1000;q=1;g=-3;p=m");
});

test("test_choosing_no_phase_clears_p", () => {
  assert.equal(choosePhase("iir:type=peak;f=1000;q=1;g=-3;p=m", ""), "iir:type=peak;f=1000;q=1;g=-3");
});
