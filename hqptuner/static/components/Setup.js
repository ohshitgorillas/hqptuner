// The connection panel: where the daemon is, who HQPTuner is to it, and
// whether the password is kept. It is the whole of an install's onboarding, so
// it renders over the app rather than inside a tab, and it is a sibling of the
// `.app` div rather than a child: `.app.offline` dims at `--o-dim` on exactly
// the condition that opens this panel, and a child would dim with it.
//
// Discovery runs on open, with no user action, and what it finds fills the host
// field. There is one daemon per machine, so there is nothing to choose between
// and nothing to list.
import { useEffect, useRef } from "preact/hooks";
import { html } from "../lib/dom.js";
import { Card } from "./common.js";
import {
  setupOpen,
  loggedOut,
  discovering,
  form,
  hostTouched,
  pageHost,
  verdict,
  loginSentence,
  closeSetup,
  detectHosts,
  fillHost,
  pinnedHost,
  submitConnection,
} from "../store/setup.js";
import { health } from "../store/signals.js";

/**
 * @param {string} key the form field to write
 * @param {string | boolean} value
 */
function setField(key, value) {
  form.value = { ...form.value, [key]: value };
}

/**
 * @param {string} key
 * @param {string} label
 * @param {string} type
 * @param {string} [placeholder]
 */
function textRow(key, label, type, placeholder) {
  // The host row carries Connect, beside the address it dials: the daemon coming up
  // later is answered by trying this address again, with nothing else to restate.
  // Detect and Connect call routes the login gate guards, so a browser that has not logged in
  // has neither: the panel it sees is the login screen.
  const trailing = key === "host" && !loggedOut.value;
  // A host the environment pins is shown, not edited: the field stays readable and copyable, and
  // Detect, which would only find another spelling of it, is not offered.
  const pinned = key === "host" && Boolean(pinnedHost.value);
  return html`
    <label class="setup-row">
      <span class="t-label">${label}</span>
      <span class="setup-input">
        <input
          data-testid=${`setup-${key}`}
          type=${type}
          placeholder=${placeholder || ""}
          readonly=${pinned}
          value=${/** @type {Record<string, string>} */ (form.value)[key]}
          onInput=${(/** @type {{ target: HTMLInputElement }} */ e) => {
            if (key === "host") hostTouched.value = true;
            setField(key, e.target.value);
          }}
        />
        ${
          trailing &&
          html`${
            !pinned &&
            html`<button type="button" data-testid="setup-detect" disabled=${discovering.value} onClick=${detectHosts}>
              Detect
            </button>`
          }
          <button type="button" data-testid="setup-connect" onClick=${() => submitConnection()}>Connect</button>`
        }
      </span>
    </label>
  `;
}

// What the last press of Connect had to say. The empty-address case is the one that
// carries links: the address is the only field the user can be told what to put in,
// and only when the daemon is on the machine they are already looking at.
/** @type {Record<string, string>} */
const VERDICTS = {
  saved: "Connected.",
  "no-host": "Enter the address of your HQPlayer Embedded machine.",
  connecting: "Connecting…",
  refused: "HQPlayer refused that username and password.",
  unreachable: "Nothing is answering at that address. Start HQPlayer Embedded, then press Connect again.",
  "no-8088":
    "HQPTuner needs HQPlayer's management username and password. " +
    "Set them with hqplayerd -u <username> <password>, or on HQPlayer's own web page at port 8088.",
  "no-answer":
    "HQPlayer answered, but its settings page at port 8088 did not. Restart HQPlayer Embedded, then press Connect again.",
  "not-answered": "HQPlayer did not answer.",
};

/** One "(enter it for me)" link: the address it names goes straight into the host field. */
function hostLink(/** @type {string} */ address) {
  return html`<button type="button" class="setup-fill" data-host=${address} onClick=${() => fillHost(address)}>
    ${"(enter it for me)"}
  </button>`;
}

// What to put in the address field, standing under it rather than waiting on a
// failed press: it is read while the field is being filled, which is before the
// user has anything to be told off about.
function hostHelp() {
  if (pinnedHost.value) {
    return html`<div class="setup-report">
      <p class="t-caption">${"The address was hard-coded when HQPTuner started, so it can't be changed here."}</p>
    </div>`;
  }
  const address = health.value && health.value.same_machine_address;
  return html`<div class="setup-report">
    <p class="t-caption">
      ${"If HQPTuner and HQPlayer run on different systems, enter the IP address of the HQPlayer system above."}
    </p>
    ${
      address &&
      html`<p class="t-caption">${"If both run on the same system, use "}<code>${address}</code> ${hostLink(address)}</p>`
    }
  </div>`;
}

// Addresses that name the machine HQPTuner runs on rather than one the browser can
// follow: loopback is the browser's own machine, and the Docker alias resolves only
// inside the container. Health's same-machine address joins them, since the alias it
// names in the image is configurable.
const SERVER_SIDE_ONLY = ["127.0.0.1", "localhost", "::1", "host.docker.internal"];

/** @param {string} host */
const serverSide = (host) =>
  SERVER_SIDE_ONLY.includes(host) || host === (health.value && health.value.same_machine_address);

/** @param {string} address the address without the brackets an IPv6 literal may arrive in */
const unbracketed = (address) => address.replace(/^\[(.*)\]$/, "$1");

// The daemon's own page, always a link, built from an address the browser can reach.
//
// The host field is what HQPTuner dials from where HQPTuner runs, and this link is
// followed by the browser, so the two are not interchangeable. When the field names
// the machine HQPTuner is on, the daemon is on that machine too, and the browser is
// already talking to it: the address in the URL bar is the one that reaches it.
//
// It opens in its own tab: this panel is where the credentials are typed, so
// navigating away from it would lose them.
function eightyEightyEight() {
  const host = unbracketed(form.value.host.trim());
  const reachable = unbracketed(!host || serverSide(host) ? pageHost.value : host);
  // An IPv6 literal is bracketed in a URL; the brackets are stripped first so they are added once.
  const authority = reachable.includes(":") ? `[${reachable}]` : reachable;
  return html`<a href=${`http://${authority}:8088/auth`} target="_blank" rel="noreferrer" data-testid="daemon-auth-link">
    ${"default web page at port 8088"}
  </a>`;
}

/** The report on the last press of Connect, or nothing before the first one. */
function report() {
  const v = verdict.value;
  if (!v) return null;
  return html`<div class="setup-report"><p class="t-caption">${v === "pinned" || v === "rejected" ? loginSentence.value : VERDICTS[v] || ""}</p></div>`;
}

/** @param {boolean} remember which option this radio is */
function rememberRow(remember, /** @type {string} */ label) {
  return html`
    <label class="setup-radio">
      <input
        type="radio"
        name="setup-remember"
        checked=${form.value.remember === remember}
        onChange=${() => setField("remember", remember)}
      />
      <span class="t-label">${label}</span>
    </label>
  `;
}

/** The connection panel, or nothing while it is closed. */
export function Setup() {
  const open = setupOpen.value;
  const panel = useRef(null);
  // Escape closes, and the first field takes focus on open. The page behind is
  // made inert by App while this is up, so the keyboard cannot walk out of the
  // panel into controls the user cannot see — a Tab-and-Enter out there staged
  // an engine change during review.
  useEffect(() => {
    if (!open) return undefined;
    /** @type {HTMLElement | null} */
    const root = panel.current;
    const first = root && root.querySelector("input");
    if (first) /** @type {HTMLInputElement} */ (first).focus();
    /** @param {KeyboardEvent} e */
    const onKey = (e) => {
      if (e.key === "Escape") closeSetup();
    };
    document.addEventListener("keydown", onKey);
    return () => document.removeEventListener("keydown", onKey);
  }, [open]);
  if (!open) return null;
  return html`
    <div
      class="setup-scrim"
      ref=${panel}
      onClick=${(/** @type {{ target: EventTarget | null, currentTarget: EventTarget | null }} */ e) => {
        // Only the scrim itself: a click that started on the card is the user
        // working in the panel, not asking to leave it.
        if (e.target === e.currentTarget) closeSetup();
      }}
    >
      <!-- What the readings after a save said, as an attribute rather than a
           sentence: the sentence is copy and copy is the owner's, and until
           there is one this is what a reader of the DOM has to go on. -->
      <div class="setup-panel" data-testid="setup-panel" data-verdict=${verdict.value || ""}>
        <${Card} title="Connection" cardClass="setup-card">
          <p class="t-caption">
            HQPTuner needs two things to run: the address of your HQPlayer Embedded daemon, and its credentials.
          </p>
          <p class="t-caption">
            ${"If you haven't set the credentials already, do that by running "}
            <code>${"hqplayerd -u <username> <password>"}</code>${" on the HQPlayer machine, or change it from the "}${eightyEightyEight()}${
              ". The " + 'defaults are "hqplayer" and "password"; if they don\'t work, changing them usually will.'
            }
          </p>
          ${textRow("host", "The address where HQPTuner reaches HQPlayer Embedded:", "text")} ${report()} ${hostHelp()}
          ${textRow("username", "Username", "text")}
          ${textRow(
            "password",
            "Password",
            "password",
            form.value.hasPassword ? "Leave blank to keep the stored password" : "Leave empty to keep the default",
          )}
          <div class="setup-remember">
            ${rememberRow(true, "Let HQPTuner store my password")}
            ${rememberRow(false, "Ask every time HQPTuner starts")}
            <p class="t-caption" data-testid="setup-remember-note">Stored as plain text on this computer.</p>
          </div>
          <div class="setup-buttons">
            <button type="button" data-testid="setup-save" onClick=${() => submitConnection(true)}>Save</button>
            ${loggedOut.value ? null : html`<button type="button" data-testid="setup-close" onClick=${closeSetup}>Close</button>`}
          </div>
        <//>
      </div>
    </div>
  `;
}
