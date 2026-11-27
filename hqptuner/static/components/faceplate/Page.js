// The faceplate's page: one section per engaged stage, in signal order, as model/shell/page.js decides from the running
// path, the running matrix engine and the browser's Top of page preference. A section is an engraved header (title,
// the section's alert lines, hairline, then anything it carries on its header line) over a body, two columns unless
// the section's instrument fills it whole, and a folded section is its header line alone. Source holds the page meter
// with its Range and Frequency span, and its meter switches while the header's one row holds them, then Display, on its
// header, Matrix profile the profile select, its description and its response plot, and Resampling and Shaping the
// running chain's pickers with Filter presets on Resampling's header.

import { useRef } from "preact/hooks";
import { classNames, html } from "../../lib/dom.js";
import { truthy } from "../../lib/coerce.js";
import { pageSections } from "../../model/shell/page.js";
import { runningValue } from "../../store/resolve.js";
import { playbackPath } from "../../store/faceplate/path.js";
import { pageMeter } from "../../store/faceplate/page/meter.js";
import { conversionSections } from "../../store/faceplate/page/conversion.js";
import { topOfPage } from "../../store/ui/prefs.js";
import { alertsNow } from "../../store/faceplate/alerts.js";
import { AlertLines } from "./AlertLines.js";
import { SourceMeter } from "./page/SourceMeter.js";
import { MatrixProfileBody, ProfileLine } from "./page/MatrixProfile.js";
import { Conversion } from "./page/Conversion.js";
import { DisplayButton, SourceSwitches } from "./page/DisplayOptions.js";
import { FilterPresetsButton } from "./page/FilterPresets.js";

/** @typedef {import("../../model/shell/page.js").SectionId} SectionId */
/** @typedef {import("../../model/shell/page.js").PageSection} PageSection */
/** @typedef {import("./page/Conversion.js").Queued} Queued */

/** @type {Record<SectionId, string>} */
const TITLES = {
  source: "Source",
  matrix: "Matrix profile",
  resampling: "Resampling",
  shaping: "Shaping",
};

/**
 * One page section.
 *
 * @param {object} props
 * @param {string} props.id  the rail's stage id
 * @param {string} props.title
 * @param {boolean} [props.fill]  takes the spare height
 * @param {boolean} [props.fold]  sits on its header line, no body
 * @param {string} [props.cls]  classes beside `sec`
 * @param {string} [props.bodyCls]  classes beside `two` on the body
 * @param {boolean} [props.two]  the body is two columns; false puts the children straight in the section
 * @param {unknown} [props.head]  what the header line carries after the hairline
 * @param {unknown} [props.children]  the body
 */
export function Section({ id, title, fill = false, fold = false, cls, bodyCls, two = true, head, children }) {
  const body = two ? html`<div class=${classNames("two", bodyCls)}>${children}</div>` : children;
  const alerts = alertsNow.value.sections.get(id);
  return html`
    <section class=${classNames("sec", fill && "fill", fold && "mxfold", cls)} data-stage=${id} aria-label=${title}>
      <div class="sh">
        <span class="t">${title}</span>
        ${alerts?.length ? html`<div class="salert" role="status"><${AlertLines} alerts=${alerts} /></div>` : null}
        <span class="ln"></span>${head}
      </div>
      ${!fold && body}
    </section>
  `;
}

/**
 * What each section draws: its header contents, its body and the classes its body or itself carries. `queued` is the
 * page's one fit-pass flag, shared by every section whose copy the pass measures.
 *
 * @type {Record<SectionId, (s: PageSection, queued: Queued) => Record<string, unknown>>}
 */
const BODIES = {
  source: () => ({
    cls: classNames("psrc", pageMeter().slim && "slim"),
    head: html`<${SourceSwitches} /><${DisplayButton} />`,
    two: false,
    children: html`<${SourceMeter} />`,
  }),
  matrix: (s) => ({
    head: s.fold ? html`<${ProfileLine} />` : null,
    bodyCls: "stretch",
    children: html`<${MatrixProfileBody} />`,
  }),
  resampling: (_s, queued) => ({
    head: html`<${FilterPresetsButton} />`,
    bodyCls: conversionSections().resampling.open.length > 1 ? "both" : undefined,
    children: html`<${Conversion} section="resampling" queued=${queued} />`,
  }),
  shaping: (_s, queued) => ({ children: html`<${Conversion} section="shaping" queued=${queued} />` }),
};

/** The page: its sections from the running state and the Top of page preference. */
export function Page() {
  const queued = useRef(false);
  const sections = pageSections({
    path: playbackPath(),
    matrixOn: truthy(runningValue("matrix_enabled")),
    topOfPage: topOfPage.value,
  });
  return html`
    <main class="page">
      ${sections.map(
        (s) =>
          html`<${Section} key=${s.id} id=${s.id} title=${TITLES[s.id]} fill=${s.fill} fold=${s.fold} ...${BODIES[s.id](s, queued)} />`,
      )}
    </main>
  `;
}
