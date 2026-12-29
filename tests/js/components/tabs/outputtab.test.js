// Behavioral suite for components/tabs/OutputTab.js — the Output tab's rendered
// contract: the three master switches, the missing-device alert, the two backend
// disclosures and the DAC-correction card. The Conversion tab is gone: its cards
// (Pre-process, the narrowing bar, the two chains, Filter length) now live here,
// so this suite also pins the tab bar's four-entry shape, the merged card order,
// and that the retired tab id still lands a stale visitor on this body. The
// moved cards' own contracts are conversioncards.test.js's.
//
// Policy (docs/testing.md): public API only, one assertion per test.
// `DeviceAlert`, `deviceMissing` and the two override signals are private and
// stay that way — every case here goes through the exported `Output`, driven by
// the exported store signals (`config`, `matrixConfig`) carrying the daemon's own
// /config and /matrix forms, over a faked wire on the real REST paths.
//
// Which BACKEND section auto-opens is a pure function of the form's `backend`
// value, so it is observable here. Which one the user has manually toggled is
// not: `alsaOverride` / `netOverride` are module-private and written only from
// the disclosure head's onClick, which SSR never fires. Exporting them to reach
// the manual branch would widen the public surface to serve a test, so the
// manual-override half of the disclosure is covered in common.test.js against
// Collapsible's own props instead, and the wiring of a MANUAL toggle on this tab
// is left to the playwright hand-back protocol.
//
// State reset is total on every call: module-level signals outlive a test, so a
// partial reset makes cases pass alone and fail in sequence.
//
// Run: node --import ./tests/js/vendor-resolve.js --test tests/js/outputtab.test.js

import test from "node:test";
import assert from "node:assert/strict";
import { render } from "preact-render-to-string";

import { html } from "../../../../hqptuner/static/lib/dom.js";
import { Output } from "../../../../hqptuner/static/components/tabs/OutputTab.js";
import { TabBar, TabBody } from "../../../../hqptuner/static/components/tabs/index.js";
import { activeTab } from "../../../../hqptuner/static/store/ui/ui.js";
import { config, matrixConfig, metadata, engineState, enums } from "../../../../hqptuner/static/store/signals.js";
import { discardAll } from "../../../../hqptuner/static/store/actions.js";
import { showDescriptions, keepOptionDescriptions } from "../../../../hqptuner/static/store/ui/prefs.js";
import { resetNarrowing } from "../../../../hqptuner/static/store/narrow/state.js";
import { stagingWire } from "../../support/wire/wire.js";
import { attr, classes, elements, hasLabel } from "../../support/markup.js";
import { cardHeadAt, cardTitled, formFields, section, stateOf } from "../../support/tabform.js";
import { placed } from "../../support/order.js";

/** @typedef {import("../../support/tabform.js").FieldSpec} FieldSpec */

/**
 * @param {{
 *   cfg?: Record<string, FieldSpec>,
 *   mtx?: Record<string, FieldSpec>,
 *   file?: Record<string, string>,
 * }} [opts]
 */
async function reset({ cfg = {}, mtx = {}, file = { mode: "auto" } } = {}) {
  stagingWire();
  engineState.value = {};
  enums.value = null;
  metadata.value = null;
  showDescriptions.value = true;
  keepOptionDescriptions.value = true;
  resetNarrowing();
  matrixConfig.value = { fields: formFields(mtx) };
  config.value = { fields: formFields(cfg), file, active: "", profiles: null };
  await discardAll();
}

const tab = () => render(html`<${Output} />`);

// One card's fragment, and where a card's head starts, both keyed by the card's
// own `data-card` id and both blind to which element carries the head
// (`cardTitled` / `cardHeadAt`, tests/js/support/tabform.js). Whether a card is a disclosure is
// its own behavior — daccorrection-collapse.test.js, common.test.js — so the
// cases here neither assume it nor break on it.

// The dsp-body wrapper's full extent: from its opening tag to its matching
// close, tracked by <div>/</div> depth so nested row divs stay inside. Empty
// string when the fragment carries no dsp-body at all.
/** @param {string} frag */
const dspBody = (frag) => {
  const start = frag.indexOf('<div class="dsp-body');
  if (start < 0) return "";
  const re = /<div\b|<\/div>/g;
  re.lastIndex = start;
  let depth = 0;
  for (let m; (m = re.exec(frag));) {
    depth += m[0] === "</div>" ? -1 : 1;
    if (depth === 0) return frag.slice(start, m.index + m[0].length);
  }
  return frag.slice(start);
};

// The class list the dsp-body wrapper carries, or null when the fragment
// renders no dsp-body at all — so "the card rendered no body" cannot read as
// "the body is not dimmed".
/** @param {string} frag */
const bodyClasses = (frag) => {
  const body = elements(frag).find((el) => classes(el).includes("dsp-body"));
  return body ? classes(body) : null;
};

// Cards are named by the `data-card` their <section> carries — the card's own
// machine identity, never the words in its head (docs/testing.md rule 9).
const ALSA = "alsa-backend";
const NET = "network-backend";
const BACKEND = "backend";
const MODE = "mode";
const CORRECTION = "dac-correction";
// The correction profile row, by the schema key its field wears in `data-k`.
const DAC_MODEL = 'data-k="dac_correction_profile"';

// The missing-device alert, and which backends it speaks for: `data-backends`
// carries the wire values, space-joined.
/** @param {string} out */
const deviceAlert = (out) => elements(out).find((el) => classes(el).includes("device-alert"));
/** @param {string} out */
const alertBackends = (out) => {
  const hit = deviceAlert(out);
  return hit === undefined ? undefined : attr(hit, "data-backends");
};
// Device option sets with distinguishable labels, so a section can be shown to
// carry ITS OWN device list rather than merely "a device list".
const ALSA_DEVICES = [
  { value: "", label: "" },
  { value: "hw:0", label: "Topping DAC" },
];
const NET_DEVICES = [
  { value: "", label: "" },
  { value: "naa:1", label: "Living room NAA" },
];
/** @param {string} value */
const alsaDev = (value) => ({ value, options: ALSA_DEVICES });
/** @param {string} value */
const netDev = (value) => ({ value, options: NET_DEVICES });
// Both backends pointed at a device that is actually present.
const PRESENT = { alsa_device: alsaDev("hw:0"), net_device: netDev("naa:1") };

// --- master switches ----------------------------------------------------------

test("test_the_backend_switch_leads_the_tab", async () => {
  await reset({ cfg: { backend: "alsa", ...PRESENT } });
  assert.ok(cardHeadAt(tab(), BACKEND) >= 0);
});

test("test_the_mode_switch_leads_the_tab", async () => {
  await reset({ cfg: { backend: "alsa", ...PRESENT } });
  assert.ok(cardHeadAt(tab(), MODE) >= 0);
});

test("test_the_rate_box_carries_the_pcm_family_rate", async () => {
  await reset({ cfg: { backend: "alsa", ...PRESENT } });
  assert.ok(tab().includes('data-k="pcm_rate"'));
});

test("test_the_rate_box_carries_the_sdm_family_rate", async () => {
  await reset({ cfg: { backend: "alsa", ...PRESENT } });
  assert.ok(tab().includes('data-k="sdm_rate"'));
});

// The option a segment marks active, found by the wire value it carries in
// `data-v` (components/controls/index.js) rather than by the words on it.
/**
 * @param {string} out
 * @param {string} value
 * @returns {import("../../support/markup.js").MarkupElement}
 */
function segOption(out, value) {
  const hits = elements(out).filter((el) => el.name === "button" && attr(el, "data-v") === value);
  if (hits.length !== 1) throw new Error(`expected one option valued "${value}", found ${hits.length}`);
  return hits[0];
}

test("test_the_selected_backend_reads_back_on_its_segment", async () => {
  await reset({ cfg: { backend: "combo", ...PRESENT } });
  assert.ok(classes(segOption(tab(), "combo")).includes("active"));
});

// --- backend disclosures ------------------------------------------------------

test("test_the_alsa_section_opens_for_the_alsa_backend", async () => {
  await reset({ cfg: { backend: "alsa", ...PRESENT } });
  assert.equal(stateOf(tab(), ALSA), "open");
});

test("test_the_alsa_section_closes_for_the_network_backend", async () => {
  await reset({ cfg: { backend: "network", ...PRESENT } });
  assert.equal(stateOf(tab(), ALSA), "closed");
});

test("test_the_alsa_section_opens_for_the_combo_backend", async () => {
  await reset({ cfg: { backend: "combo", ...PRESENT } });
  assert.equal(stateOf(tab(), ALSA), "open");
});

test("test_the_network_section_opens_for_the_network_backend", async () => {
  await reset({ cfg: { backend: "network", ...PRESENT } });
  assert.equal(stateOf(tab(), NET), "open");
});

test("test_the_network_section_closes_for_the_alsa_backend", async () => {
  await reset({ cfg: { backend: "alsa", ...PRESENT } });
  assert.equal(stateOf(tab(), NET), "closed");
});

test("test_the_network_section_opens_for_the_combo_backend", async () => {
  await reset({ cfg: { backend: "combo", ...PRESENT } });
  assert.equal(stateOf(tab(), NET), "open");
});

test("test_the_alsa_section_carries_the_alsa_device_list", async () => {
  await reset({ cfg: { backend: "alsa", ...PRESENT } });
  assert.ok(section(tab(), ALSA).includes("Topping DAC"));
});

test("test_the_network_section_carries_the_network_device_list", async () => {
  await reset({ cfg: { backend: "network", ...PRESENT } });
  assert.ok(section(tab(), NET).includes("Living room NAA"));
});

test("test_a_closed_backend_section_hides_its_device_list", async () => {
  await reset({ cfg: { backend: "alsa", ...PRESENT } });
  assert.equal(section(tab(), NET).includes("Living room NAA"), false);
});

// --- a Windows daemon's local backends ----------------------------------------
// A Windows daemon's form carries `asio_device` and `wasapi_device` where a
// Linux one carries `alsa_device`, and lists its own backends on the `backend`
// select. Which sections stand on the tab follows the form.

const ASIO = "asio-backend";
const WASAPI = "wasapi-backend";
const ASIO_DEVICES = [
  { value: "", label: "" },
  { value: "asio:1", label: "Studio ASIO" },
];
const WASAPI_DEVICES = [
  { value: "", label: "" },
  { value: "wasapi:1", label: "Desk speakers" },
];
/** @param {string} value */
const asioDev = (value) => ({ value, options: ASIO_DEVICES });
/** @param {string} value */
const wasapiDev = (value) => ({ value, options: WASAPI_DEVICES });
const WINDOWS = { asio_device: asioDev("asio:1"), wasapi_device: wasapiDev("wasapi:1"), net_device: netDev("naa:1") };
const WINDOWS_BACKENDS = ["asio", "wasapi", "network", "combo"];
/** @param {string} value */
const offered = (value) => ({ value, options: WINDOWS_BACKENDS.map((v) => ({ value: v, label: v })) });

// The values the backend switch offers, in order, off each option's `data-v`.
/** @param {string} out */
const backendValues = (out) =>
  elements(section(out, BACKEND))
    .filter((el) => el.name === "button" && attr(el, "data-v") !== undefined)
    .map((el) => attr(el, "data-v"));

test("test_the_backend_switch_offers_the_backends_the_form_lists", async () => {
  await reset({ cfg: { backend: offered("asio"), ...WINDOWS } });
  assert.deepEqual(backendValues(tab()), WINDOWS_BACKENDS);
});

test("test_the_asio_section_opens_for_the_asio_backend", async () => {
  await reset({ cfg: { backend: "asio", ...WINDOWS } });
  assert.equal(stateOf(tab(), ASIO), "open");
});

test("test_the_wasapi_section_opens_for_the_wasapi_backend", async () => {
  await reset({ cfg: { backend: "wasapi", ...WINDOWS } });
  assert.equal(stateOf(tab(), WASAPI), "open");
});

test("test_the_asio_section_closes_for_the_wasapi_backend", async () => {
  await reset({ cfg: { backend: "wasapi", ...WINDOWS } });
  assert.equal(stateOf(tab(), ASIO), "closed");
});

for (const card of [ASIO, WASAPI]) {
  test(`test_the_${card}_section_opens_for_the_combo_backend`, async () => {
    await reset({ cfg: { backend: "combo", ...WINDOWS } });
    assert.equal(stateOf(tab(), card), "open");
  });
}

test("test_the_asio_section_carries_the_asio_device_list", async () => {
  await reset({ cfg: { backend: "asio", ...WINDOWS } });
  assert.ok(section(tab(), ASIO).includes("Studio ASIO"));
});

test("test_a_form_with_no_alsa_device_renders_no_alsa_section", async () => {
  await reset({ cfg: { backend: "asio", ...WINDOWS } });
  assert.equal(cardHeadAt(tab(), ALSA), -1);
});

test("test_a_blank_asio_device_warns_that_the_backend_has_no_output", async () => {
  await reset({ cfg: { backend: "asio", ...WINDOWS, asio_device: asioDev("") } });
  assert.equal(alertBackends(tab()), "asio");
});

test("test_combo_names_every_windows_backend_that_has_no_device", async () => {
  await reset({
    cfg: { backend: "combo", asio_device: asioDev(""), wasapi_device: wasapiDev(""), net_device: netDev("") },
  });
  assert.deepEqual(String(alertBackends(tab())).split(" "), ["asio", "wasapi", "network"]);
});

// --- a Mac daemon's local backend ---------------------------------------------
// A Mac daemon's form carries five `coreaudio_*` fields where a Linux one carries
// the ALSA section's six: it has no buffer time.

const COREAUDIO = "coreaudio-backend";
const COREAUDIO_DEVICES = [
  { value: "83", label: "MacBook Pro Speakers" },
  { value: "110", label: "iPhone Microphone" },
];
const MAC = {
  coreaudio_device: { value: "83", options: COREAUDIO_DEVICES },
  coreaudio_offset: "0",
  coreaudio_bits: "24",
  coreaudio_dop: false,
  coreaudio_anydsd: false,
  net_device: netDev("naa:1"),
};

// The schema key of every field a card renders, off each one's `data-k`.
/** @param {string} frag */
const fieldKeys = (frag) =>
  elements(frag)
    .map((el) => attr(el, "data-k"))
    .filter((key) => key !== undefined);

test("test_the_coreaudio_section_holds_exactly_the_five_settings_of_the_mac_form", async () => {
  await reset({ cfg: { backend: "coreaudio", ...MAC } });
  assert.deepEqual(fieldKeys(section(tab(), COREAUDIO)).sort(), [
    "coreaudio_anydsd",
    "coreaudio_bits",
    "coreaudio_device",
    "coreaudio_dop",
    "coreaudio_offset",
  ]);
});

test("test_a_mac_form_renders_no_alsa_section", async () => {
  await reset({ cfg: { backend: "coreaudio", ...MAC } });
  assert.equal(cardHeadAt(tab(), ALSA), -1);
});

for (const [backend, state] of [
  ["coreaudio", "open"],
  ["combo", "open"],
  ["network", "closed"],
]) {
  test(`test_the_coreaudio_section_is_${state}_for_the_${backend}_backend`, async () => {
    await reset({ cfg: { backend, ...MAC } });
    assert.equal(stateOf(tab(), COREAUDIO), state);
  });
}

// The rescan control, by its own `data-testid` — the words on the button are
// owner copy (docs/testing.md rule 9). Both backend sections render one, so the
// case reads the ALSA section's own fragment rather than the whole tab.
const RESCAN = 'data-testid="rescan"';

test("test_the_alsa_section_offers_a_rescan_for_a_device_that_reappears", async () => {
  await reset({ cfg: { backend: "alsa", ...PRESENT } });
  assert.ok(section(tab(), ALSA).includes(RESCAN));
});

// --- missing-device alert -----------------------------------------------------

test("test_a_blank_alsa_device_warns_that_the_backend_has_no_output", async () => {
  await reset({ cfg: { backend: "alsa", alsa_device: alsaDev(""), net_device: netDev("naa:1") } });
  assert.equal(alertBackends(tab()), "alsa");
});

test("test_a_device_that_left_the_option_set_warns", async () => {
  await reset({ cfg: { backend: "alsa", alsa_device: alsaDev("hw:9"), net_device: netDev("naa:1") } });
  assert.equal(alertBackends(tab()), "alsa");
});

test("test_a_device_that_is_present_raises_no_warning", async () => {
  await reset({ cfg: { backend: "alsa", ...PRESENT } });
  assert.equal(tab().includes("device-alert"), false);
});

test("test_an_unloaded_form_raises_no_warning", async () => {
  await reset({ cfg: { backend: "alsa" } });
  assert.equal(tab().includes("device-alert"), false);
});

test("test_the_inactive_backends_missing_device_raises_no_warning", async () => {
  await reset({ cfg: { backend: "alsa", alsa_device: alsaDev("hw:0"), net_device: netDev("") } });
  assert.equal(tab().includes("device-alert"), false);
});

test("test_the_network_backend_warns_about_its_own_missing_device", async () => {
  await reset({ cfg: { backend: "network", alsa_device: alsaDev(""), net_device: netDev("") } });
  assert.equal(alertBackends(tab()), "network");
});

test("test_combo_names_both_backends_when_neither_has_a_device", async () => {
  await reset({ cfg: { backend: "combo", alsa_device: alsaDev(""), net_device: netDev("") } });
  assert.deepEqual(String(alertBackends(tab())).split(" "), ["alsa", "network"]);
});

// DELETED: "the alert says how to recover the device", which read the recovery
// advice out of the alert's sentence. There is no state behind that clause — it
// is copy end to end (docs/testing.md rule 9).

// --- cards --------------------------------------------------------------------

// The reorganization moved the old General card's residents to the tabs that
// own them (Volume, System, Matrix) — the pre-process pair came BACK with the
// Conversion merge and is pinned as rendering here, in conversioncards.test.js.
// The form still CARRIES every moved field — the seed below stages them all —
// so an Output tab that kept rendering any of them would show it here.
// Each moved control by its own schema key, which is what its field wears in
// `data-k` — never the label announcing it (docs/testing.md rule 9).
const MOVED_AWAY = ["channels", "gain_comp", "idle_time", "quick_pause", "short_buffer", "upnp_freewheel"];
const MOVED_FORM = {
  channels: "2",
  gain_comp: "0.0",
  idle_time: "0",
  quick_pause: false,
  short_buffer: "0",
  upnp_freewheel: false,
  junk_filter: "0",
  pre_before_meter: false,
};

test("test_no_general_card_stands_on_the_tab_any_more", async () => {
  await reset({ cfg: { backend: "alsa", ...PRESENT, ...MOVED_FORM } });
  assert.equal(cardHeadAt(tab(), "general"), -1);
});

// Each absence carries its own anchor: the same reader must still find a field
// that DOES render here, so a reader that stopped finding anything cannot pass
// these.
for (const key of MOVED_AWAY) {
  test(`test_the_${key}_field_no_longer_renders_on_the_output_tab`, async () => {
    await reset({ cfg: { backend: "alsa", ...PRESENT, ...MOVED_FORM } });
    const out = tab();
    assert.deepEqual({ moved: hasLabel(out, key), anchor: hasLabel(out, "pcm_rate") }, { moved: false, anchor: true });
  });
}

// Top to bottom: the ENGAGE|BYPASS gate strip, then the body wrapper. The
// DAC model row must fall INSIDE the dsp-body's extent (opening tag to matching
// close), so a DAC model row rendered after the body's close, or above the gate,
// fails.
test("test_the_correction_profile_sits_in_a_body_below_the_gate_strip", async () => {
  await reset({ cfg: { backend: "alsa", ...PRESENT }, mtx: { post_correction_enabled: true } });
  const frag = cardTitled(tab(), CORRECTION);
  const at = [frag.indexOf('<span class="segment">'), frag.indexOf('<div class="dsp-body')];
  assert.deepEqual([at, dspBody(frag).includes(DAC_MODEL)], [placed(at), true]);
});

// Off state: the body wrapper carries the `off` class AND the DAC model row sits
// inside its extent — a dimmed wrapper with the row rendered outside it
// would dim nothing.
test("test_the_correction_profile_is_dimmed_while_dac_correction_is_off", async () => {
  await reset({ cfg: { backend: "alsa", ...PRESENT }, mtx: { post_correction_enabled: false } });
  const body = dspBody(cardTitled(tab(), CORRECTION));
  assert.deepEqual([body.startsWith('<div class="dsp-body off">'), body.includes(DAC_MODEL)], [true, true]);
});

// On state: the body wrapper is rendered AND carries no dimming mark. A card
// that renders no body at all is a regression, not a pass, so the live case
// pins the wrapper's presence rather than the absence of a substring.
test("test_the_correction_profile_is_live_once_dac_correction_is_on", async () => {
  await reset({ cfg: { backend: "alsa", ...PRESENT }, mtx: { post_correction_enabled: true } });
  const cls = bodyClasses(cardTitled(tab(), CORRECTION));
  assert.deepEqual([cls === null, (cls || []).includes("off")], [false, false]);
});

// The old indented layout is gone from this card entirely. The card must be
// FOUND for that to mean anything: `cardTitled` answers "" for a card that never
// rendered, and "" carries no indent either.
test("test_the_dac_correction_card_has_no_indented_layout", async () => {
  await reset({ cfg: { backend: "alsa", ...PRESENT }, mtx: { post_correction_enabled: false } });
  const out = tab();
  assert.deepEqual(
    [cardHeadAt(out, CORRECTION) >= 0, cardTitled(out, CORRECTION).includes('<div class="indent')],
    [true, false],
  );
});

test("test_the_dac_correction_card_carries_the_correction_profile", async () => {
  await reset({ cfg: { backend: "alsa", ...PRESENT }, mtx: { post_correction_enabled: true } });
  assert.ok(cardTitled(tab(), CORRECTION).includes(DAC_MODEL));
});

// --- the merged tab ------------------------------------------------------------
// The Conversion tab is gone. The bar offers exactly four tabs; its cards now
// stand on this tab in a fixed order; and the retired id "resampling", left in a
// stale visitor's saved UI state, still lands on this body rather than on a
// blank page.

/**
 * @param {string} value
 * @param {string} label
 */
const opt = (value, label) => ({ value, options: [{ value, label }] });
const CHAINS = {
  filter1x: opt("1", "poly-sinc-gauss-long"),
  filter: opt("2", "poly-sinc-xtr-mp"),
  oversampling1x: opt("3", "poly-sinc-short-mp"),
  oversampling: opt("4", "closed-form-M"),
};
const PREP = { junk_filter: "0", pre_before_meter: false };
const FULL = { backend: "alsa", ...PRESENT, ...CHAINS, ...PREP };

// Each tab button by the `data-testid` it carries — the button's own machine
// identity, so the words on it stay the owner's (docs/testing.md rule 9).
/** @param {string} out */
const tabIds = (out) =>
  elements(out)
    .filter((el) => el.name === "button" && (attr(el, "data-testid") || "").startsWith("tab-"))
    .sort((a, b) => a.start - b.start)
    .map((el) => attr(el, "data-testid"));

test("test_the_tab_bar_offers_exactly_output_volume_matrix_system_in_order", async () => {
  await reset({ cfg: FULL });
  assert.deepEqual(tabIds(render(html`<${TabBar} />`)), ["tab-output", "tab-volume", "tab-matrix", "tab-system"]);
});

test("test_the_bar_offers_no_conversion_tab", async () => {
  await reset({ cfg: FULL });
  assert.equal(tabIds(render(html`<${TabBar} />`)).includes("tab-conversion"), false);
});

test("test_the_bar_offers_no_resampling_tab", async () => {
  await reset({ cfg: FULL });
  assert.equal(tabIds(render(html`<${TabBar} />`)).includes("tab-resampling"), false);
});

test("test_a_stale_resampling_tab_id_renders_the_output_tab_body", async () => {
  await reset({ cfg: FULL });
  activeTab.value = "resampling";
  assert.ok(cardHeadAt(render(html`<${TabBody} />`), BACKEND) >= 0);
});

// Top to bottom: the Backend/Mode/Rate top row, then the moved Conversion cards,
// then the cards that were already Output's. Each landmark is a card id, so the
// ORDER is what this pins and a card changing its disclosure — or its wording —
// does not move it.
const CARD_ORDER = [BACKEND, "pre-process", "narrow-filters", "pcm-chain", "sdm-chain", CORRECTION, ALSA, NET];

test("test_the_merged_cards_stand_in_order_from_the_top_row_to_the_backends", async () => {
  await reset({ cfg: FULL });
  const out = tab();
  const at = CARD_ORDER.map((card) => cardHeadAt(out, card));
  assert.ok(
    at.every((pos, i) => pos >= 0 && (i === 0 || pos > at[i - 1])),
    `landmarks out of order: ${at}`,
  );
});

// The FFT filter length setting stands inside a chain card now, so the card it
// used to have is gone even in the one state that used to render it: an FFT
// filter selected. Matched on the raw attribute rather than through a card
// reader, so a card resurrected as some element other than a <section> is
// caught too.
test("test_no_filter_length_card_stands_on_the_tab_with_an_fft_filter_selected", async () => {
  await reset({ cfg: { ...FULL, filter1x: opt("7", "sinc-L (FFT)") } });
  assert.equal(/\sdata-card="filter-length"/.test(tab()), false);
});

test("test_a_missing_device_still_warns_above_the_top_row", async () => {
  await reset({ cfg: { ...FULL, alsa_device: alsaDev("") } });
  const out = tab();
  const alert = deviceAlert(out);
  const at = [alert === undefined ? -1 : alert.start, cardHeadAt(out, BACKEND)];
  assert.deepEqual(at, placed(at));
});
