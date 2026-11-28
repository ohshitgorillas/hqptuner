// The Station builder's check lines: what a step prints for its check. While the check runs, and after, the lines the
// wizard prints; once its answer lands, the verdict line; a refused call, the reason; and always the cost the check
// states on its line. `ran` runs the check and hands a landed answer to the step, which decides what it writes.

import { html } from "../../../lib/dom.js";
import { checkOf, runCheck } from "../../../store/faceplate/builders/station-checks.js";
import { copyEpoch } from "../../../store/faceplate/builders/station.js";

/**
 * Run check `kind` and hand its answer to `write` once the answer has landed; a refused call writes nothing, and nor
 * does an answer that lands after a later tap, a clear or a reset of the copy.
 *
 * @param {import("../../../store/faceplate/builders/station-checks.js").Kind} kind
 * @param {object | undefined} body  what the route is asked
 * @param {(answer: any) => void} write
 * @returns {Promise<void>}
 */
export async function ran(kind, body, write) {
  const copy = copyEpoch();
  const current = await runCheck(kind, body);
  const state = checkOf(kind);
  if (current && copy === copyEpoch() && state.phase === "done") write(state.answer);
}

/**
 * One check's printed lines, its verdict and its cost line.
 *
 * @param {{ kind: import("../../../store/faceplate/builders/station-checks.js").Kind, cost: string,
 *   lines?: string[], say?: (answer: any) => string }} props  lines and say stand in for the check's own running lines and verdict
 */
export function CheckLines({ kind, cost, lines, say }) {
  const state = checkOf(kind);
  const done = state.phase === "done";
  const verdict = done ? (say ? say(state.answer) : state.verdict) : "";
  return html`
    <div class="stlines" data-check=${kind}>
      ${state.phase === "idle" ? null : (lines ?? state.lines).map((l) => html`<p class="stline">${l}</p>`)}
      ${verdict ? html`<p class="stline">${verdict}</p>` : null}
      ${state.phase === "failed" ? html`<p class="stline">${state.why}</p>` : null}
      <p class="pbcap stcost">${cost}</p>
    </div>
  `;
}
