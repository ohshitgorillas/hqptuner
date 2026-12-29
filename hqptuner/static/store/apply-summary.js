// Apply-report summarization: turns the backend's apply report into the
// {ok, text} pair the apply pill and the pending bar both render.
//
// Pure apart from the names: its one store import is the wire-key label
// lookup, which reads the static control catalog and the loaded /api/metadata
// names and nothing else. That is why it can sit outside the three-tree modules
// with no risk of an import cycle. store/actions.js imports `summarize`, the
// hardware card `replacedText`, and the backup upload `replacedText` and
// `persistentFailure`; the rest stays private to this module.

import { engineStopped, liveFailureText, wireLabel } from "./ui/wirelabels.js";

// `count` is the number of staged edits captured before apply — the http/matrix
// lanes each collapse many field edits into a single POST, so counting reports
// ("2 staged" -> "Applied 1 change") undercounts the real changes.
/**
 * @typedef {object} Verdict
 *   What the apply pill and the pending bar render. `text` is the sentence the
 *   reader gets and is the owner's to reword; `code` names WHICH outcome this
 *   is, and the fields beside it carry the parts the sentence interpolates. An
 *   apply has two axes — what the apply itself did, and how its preset save went
 *   — so `save` rides alongside `code` rather than replacing it.
 *   `lastApply` is annotated with this type rather than left to inference:
 *   `signal(null)` alone infers `any`, and a caller reading a field name that
 *   does not exist would then type-check clean. That annotation names a bare
 *   `value` property rather than a signal type, because the vendored signals
 *   typings export no `Signal` name and `.value` is the whole of what callers
 *   touch.
 * @property {boolean} ok
 * @property {string} code
 * @property {string} text
 * @property {string[]} [settings] live setters that failed (live-failed, live-unavailable)
 * @property {string[]} [fields] fields that did not converge (persist-refused)
 * @property {string} [reason] why the persistent lane declined (persist-refused)
 * @property {string} [endpoint] the output endpoint that was absent (endpoint-missing)
 * @property {string} [preset] the preset switched to, or saved into
 * @property {number} [changes] staged edits the apply carried
 * @property {boolean} [warned] the apply landed, with something the reader has to be told
 * @property {string} [save] "ok" | "warned", absent when nothing was saved; a failed save is a refusal
 *
 * @typedef {object} LiveResult
 *   One live setter's outcome (writer.py, readback-verified).
 * @property {boolean} ok
 * @property {string} setting
 * @property {string} [error]
 * @property {string} [code] daemon_unavailable | daemon_refused | invalid_input, on a failure
 *
 * @typedef {object} SwitchResult
 *   A preset switch's outcome (presetlane.switch). The empty name is the
 *   picker's "(no preset)".
 * @property {string} name
 *
 * @typedef {object} PersistentResult
 *   The config lane's outcome (http.restore).
 * @property {boolean} [applied]
 * @property {string} [reason] unconverged | unavailable | credentials
 * @property {string} [error]
 * @property {string} [code] the declined lane's refusal code
 * @property {Record<string, unknown>} [diff] the fields that did not converge
 * @property {{ net_device?: { want: string | null } }} [unfixable] `want` is null when the report cannot name the device
 * @property {ReplacedDevice[]} [replaced] on an applied report
 *
 * @typedef {object} ReplacedDevice
 *   An output device HQPlayer put another in place of (http.readback). Both are the names a reader knows them by.
 * @property {string} field
 * @property {string} wanted
 * @property {string} in_use
 *
 * @typedef {object} SaveResult
 *   A save that reached the store; one that did not is a refusal. A WARNED save is still a save.
 * @property {string} name
 * @property {string} [warning]
 *
 * @typedef {object} ApplyReport
 *   The whole apply report (core/applyops).
 * @property {LiveResult[]} [live]
 * @property {SwitchResult} [switched]
 * @property {PersistentResult} [persistent]
 *
 * @typedef {object} ApplyAnswer
 *   What POST /api/config/apply answers with: the report, and the preset save or auto-save beside it.
 * @property {ApplyReport} report
 * @property {SaveResult} [saved]
 * @property {SaveResult | null} [autosaved]
 */

/**
 * @param {string} code
 * @param {string} text
 * @param {Partial<Verdict>} [data] the parts the sentence interpolates
 * @returns {Verdict}
 */
const failure = (code, text, data) => ({ ok: false, code, text, ...data });

// A live setter that didn't take. Reported first and alone — a rejected setting
// is the most actionable thing the report can carry. The report names only the
// setting, so the value each setter was sent comes from the staged live half.
/**
 * @param {ApplyReport} report
 * @param {Record<string, Record<string, string>>} live the staged live half the apply sent, by setter key
 * @returns {Verdict | null}
 */
function liveFailure(report, live) {
  const fails = (report.live || []).filter((x) => !x.ok);
  if (!fails.length) return null;
  const sent = Object.fromEntries(Object.entries(live).map(([key, params]) => [key, params.value]));
  const settings = fails.map((f) => f.setting);
  // An engine that stopped answering explains every other failure in the same
  // apply, so one such entry decides the verdict for the whole list. The test is
  // the one liveFailureText words the sentence by, so code and text agree.
  const code = engineStopped(fails) ? "live-unavailable" : "live-failed";
  return failure(code, liveFailureText(fails, sent), { settings });
}

// The causes that carry their own wording, each because the generic "Applying the
// settings failed" sentence would bury the one thing the reader can act on: which
// endpoint went missing, or that the password is what is wrong. Held apart from
// the fall-through below so that adding a third named cause does not keep
// growing one function.
/**
 * @param {PersistentResult} p
 * @returns {Verdict | null} null when no named cause applies
 */
function namedCause(p) {
  const nd = p.unfixable && p.unfixable.net_device;
  if (nd) return missingDevice(nd.want);
  // A refused credential arrives with the backend's own sentence, which is already
  // the owner-approved copy: it replaces the whole caption rather than being
  // interpolated into "Applying the settings failed: ...", the way the other branches read.
  // `error` is optional on the report generally, so this reads it rather than
  // asserting it: a refusal that somehow arrived without its sentence falls
  // through to the generic paths, which is a worse caption but never an empty one.
  if (p.code === "no_credentials" && p.error) return failure("persist-credentials", p.error);
  return null;
}

// `want` is nullable on the wire, so a report can lack the device's name; the
// sentence then says the device is missing rather than print an absent name.
/**
 * @param {string | null} want the output device the settings named
 * @returns {Verdict}
 */
function missingDevice(want) {
  if (want === null)
    return failure("endpoint-missing", "HQPlayer's output device is missing, so the settings were not applied.");
  return failure(
    "endpoint-missing",
    `HQPlayer has no output device named "${want}", so the settings were not applied.`,
    { endpoint: want },
  );
}

/**
 * What the reader is told when a persistent write did not land, or null when it did.
 * @param {PersistentResult} [p] absent when the apply carried no persistent lane
 * @returns {Verdict | null}
 */
export function persistentFailure(p) {
  if (!p || p.applied) return null;
  const named = namedCause(p);
  if (named) return named;
  if (p.error) return failure("persist-error", `Applying the settings failed: ${p.error}`);
  const fields = Object.keys(p.diff || {});
  const reason = p.reason || "unconfirmed";
  return failure("persist-refused", refusedText(p.reason, fields), { reason, fields });
}

// An unconverged apply names the fields that kept their old values, each by the
// label the page gives its control, since the reader knows a setting by that
// label and not by the daemon's config key. A refusal that gave no reason says
// the change went unconfirmed. Any other reason is quoted with the fields it
// carried. In both lists a field no control names reads as its words,
// underscores turned to spaces, never as its raw key.
/**
 * @param {string | undefined} reason
 * @param {string[]} fields the wire keys that did not converge
 * @returns {string}
 */
function refusedText(reason, fields) {
  if (reason === "unconverged" && fields.length) {
    return `HQPlayer restarted but kept its old values for: ${fields.map(fieldWords).join(", ")}.`;
  }
  if (!reason) return "HQPlayer restarted, but the change could not be confirmed.";
  const which = fields.length ? ` for: ${fields.map(fieldWords).join(", ")}` : "";
  return `Applying the settings failed (${reason})${which}.`;
}

/**
 * A field's UI label, or its key with the underscores as spaces when no control edits it.
 * @param {string} key a /config form field
 * @returns {string}
 */
function fieldWords(key) {
  const label = wireLabel(key);
  return label === key ? key.replaceAll("_", " ") : label;
}

// How a switch target names itself in the report. The empty name is the picker's
// "(no preset)" — dropping the active-preset bookmark — so quoting it as a preset
// name would print `Switched to ""`.
const switchName = (/** @type {SwitchResult} */ sw) => (sw.name ? `"${sw.name}"` : "(no preset)");

// What went right, before the save lane is appended.
/**
 * @param {SwitchResult | undefined} sw absent when the apply switched no preset
 * @param {number} count
 * @returns {Verdict}
 */
function success(sw, count) {
  const changes = count ? `${count} change${count === 1 ? "" : "s"}` : "";
  if (!sw) return { ok: true, code: "applied", text: `Applied ${changes || "no changes"}`, changes: count };
  return {
    ok: true,
    code: "switched",
    text: `Switched to ${switchName(sw)}${changes ? ` + ${changes}` : ""}`,
    preset: sw.name,
    changes: count,
  };
}

// The save lane's outcome, appended to what the apply itself did. A WARNED save
// is still a save: the preset is on disk and only hqplayerd's own mirror of it is
// behind, so it reads as a success carrying the caveat rather than a failure —
// reporting it as failed is what sent a user hunting for a preset already there.
/**
 * @param {Verdict} base what the apply itself did
 * @param {SaveResult} [saved] absent when the apply saved no preset
 * @returns {Verdict}
 */
function savedSummary(base, saved) {
  if (!saved) return base;
  const { text } = base;
  const caveat = saved.warning ? ` — ${saved.warning}` : "";
  return {
    ...base,
    text: `${text} · saved to "${saved.name}"${caveat}`,
    save: saved.warning ? "warned" : "ok",
    preset: saved.name,
  };
}

/**
 * What the reader is told of the output devices HQPlayer replaced. It follows the sentence that says what landed.
 * @param {ReplacedDevice[]} replaced at least one
 * @returns {string}
 */
export const replacedText = (replaced) =>
  replaced
    .map(
      (d) =>
        `HQPlayer couldn't locate the desired output device "${d.wanted}", so output will be directed to "${d.in_use}" instead.`,
    )
    .join(" ");

// An apply that landed with another output device in use is a success the reader
// has to be warned about, so its text gains a sentence and its code stays.
/**
 * @param {Verdict} base the success, its save included
 * @param {ReplacedDevice[]} [replaced]
 * @returns {Verdict}
 */
function replacedSummary(base, replaced = []) {
  if (!replaced.length) return base;
  return { ...base, text: `${base.text}. ${replacedText(replaced)}`, warned: true };
}

/**
 * The one-line verdict for an apply: the first failure the report carries, or what the
 * apply did plus how its preset save went.
 * @param {ApplyAnswer} answer
 * @param {number} count staged edits, captured before the apply cleared them
 * @param {Record<string, Record<string, string>>} [live] the staged set's live half, captured likewise
 * @returns {Verdict}
 */
export function summarize(answer, count, live = {}) {
  const { report } = answer;
  const sw = report.switched;
  const failed = liveFailure(report, live) || persistentFailure(report.persistent);
  if (failed) return failed;

  return replacedSummary(savedSummary(success(sw, count), answer.saved), report.persistent?.replaced);
}
