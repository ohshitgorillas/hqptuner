// DOM-free decisions the Station builder's walk makes: the steps in their order, and where Next and Back land, by way of
// the disambiguation page after Device while it applies. Each takes its facts as an argument, returns a value and leaves
// its arguments as they were.

import { nextStep, prevStep } from "./builder.js";

/** The walk's step ids, in the owner's order. */
export const STEP_IDS = ["name", "backend", "device", "connection", "mode", "rates", "bits", "volume", "hardware"];

/** The listings of one device that make the disambiguation page apply. */
const TWO_LISTINGS = 2;

/**
 * The disambiguation page: a temporary page after Device while two listings are included and its check has not run on
 * them. It is not a step: no rail entry, no Overview row, no step number.
 */
export const DISAMBIGUATION = "usb";

/**
 * @typedef {{ listed: number, ran: boolean }} Pair  how many listings are included; whether the disambiguation check has
 *   run on them
 */

/**
 * Whether the disambiguation page applies: two listings included and its check not run on them.
 *
 * @param {Pair} pair
 * @returns {boolean}
 */
const disambiguates = ({ listed, ran }) => listed === TWO_LISTINGS && !ran;

/**
 * The page Next lands on from Device or from the disambiguation page: that page from Device while it applies, else
 * Connection.
 *
 * @param {string} id  `device` or the disambiguation page
 * @param {Pair} pair
 * @returns {string}
 */
export const nextAround = (id, pair) => (id === "device" && disambiguates(pair) ? DISAMBIGUATION : "connection");

/**
 * The page Back lands on from Connection or from the disambiguation page: that page from Connection while it applies, so
 * Back retraces the way Next came, else Device.
 *
 * @param {string} id  `connection` or the disambiguation page
 * @param {Pair} pair
 * @returns {string}
 */
export const backAround = (id, pair) => (id === "connection" && disambiguates(pair) ? DISAMBIGUATION : "device");

/** No step of the walk is passed over. */
const NONE_SKIPPED = () => false;

/**
 * The page Next lands on from `id`: the next step, by way of the disambiguation page from Device, else the overview.
 *
 * @param {string} id
 * @param {Pair} pair
 * @returns {string}
 */
export const nextOf = (id, pair) =>
  id === "device" || id === DISAMBIGUATION
    ? nextAround(id, pair)
    : nextStep(STEP_IDS, STEP_IDS.indexOf(id), NONE_SKIPPED);

/**
 * The page Back lands on from `id`: the step before, by way of the disambiguation page from Connection, else the
 * overview.
 *
 * @param {string} id
 * @param {Pair} pair
 * @returns {string}
 */
export const backOf = (id, pair) =>
  id === "connection" || id === DISAMBIGUATION
    ? backAround(id, pair)
    : prevStep(STEP_IDS, STEP_IDS.indexOf(id), NONE_SKIPPED);

/** The 48k base every dial tier is a multiple of, in Hz. */
const BASE = 48000;

/** The multiple of the base each fixed Connection answer carries per band; 0 is a band that carries none. */
const FIXED = { coax: { pcm: 4, sdm: 64 }, toslink: { pcm: 2, sdm: 0 } };

/** DoP carries one DSD bit per carrier bit at 16 carrier bits per sample, so a DSD rate rides a PCM rate a sixteenth of it. */
const DOP_DIVISOR = 16;

/**
 * Whether `list` holds a tier's 48k member or its 44.1k twin.
 *
 * @param {number[]} list  announced rates, integer Hz
 * @param {number} hz  the tier's 48k member
 * @returns {boolean}
 */
const carries = (list, hz) => list.includes(hz) || list.includes(Math.round((hz * 44100) / BASE));

/**
 * @typedef {object} Limits  the highest tier of each band a connection carries, as the 48k member's Hz; 0 for a band it
 *   carries none of, and a band left out is not limited
 * @property {number} [pcm]
 * @property {number} [sdm]
 */

/**
 * The rate limits a Connection answer fixes. Coax and Toslink fix them themselves. USB or I2S takes the highest tier of
 * each band the device announced, either member of a tier counting and, with DoP on, a DSD tier whose PCM carrier was
 * announced; a device that announced nothing fixes nothing.
 *
 * @param {string} answer  `usb`, `coax` or `toslink`
 * @param {{ pcm: string[], sdm: string[] }} tiers  the dial's menus, each tier's 48k member, lowest first
 * @param {{ pcm_rates: number[], dsd_rates: number[] } | null} [caps]  what the Connection check announced
 * @param {boolean} [dop]  whether the copy sends DSD over PCM
 * @returns {Limits}
 */
export function limitsOf(answer, tiers, caps = null, dop = false) {
  const fixed = FIXED[/** @type {keyof typeof FIXED} */ (answer)];
  if (fixed) {
    const at = (/** @type {"pcm" | "sdm"} */ band) =>
      Number(tiers[band].find((v) => Number(v) === fixed[band] * BASE) ?? 0);
    return { pcm: at("pcm"), sdm: at("sdm") };
  }
  if (!caps) return {};
  const top = (/** @type {"pcm" | "sdm"} */ band, /** @type {(hz: number) => boolean} */ reach) =>
    Number(tiers[band].filter((v) => reach(Number(v))).at(-1) ?? 0);
  return {
    pcm: top("pcm", (hz) => carries(caps.pcm_rates, hz)),
    sdm: top("sdm", (hz) => carries(caps.dsd_rates, hz) || (dop && carries(caps.pcm_rates, hz / DOP_DIVISOR))),
  };
}

/**
 * Whether a device is on USB or I2S: the announcement names it and carries a PCM rate above 4x, the most coax carries.
 *
 * @param {{ device: string, pcm_rates: number[] } | null} caps  the announcement the app holds
 * @param {string} device  the station's device, as the announcement names devices
 * @returns {boolean}
 */
export const onUsbOrI2s = (caps, device) =>
  caps !== null && caps.device === device && caps.pcm_rates.some((hz) => hz > FIXED.coax.pcm * BASE);

/**
 * The limits a device on USB or I2S takes from the announcement the app holds, or null where the announcement is not that
 * device's or carries no PCM rate above 4x.
 *
 * @param {{ device: string, pcm_rates: number[], dsd_rates: number[] } | null} caps  the announcement the app holds
 * @param {string} device  the station's device, as the announcement names devices
 * @param {{ pcm: string[], sdm: string[] }} tiers  the dial's menus, each tier's 48k member, lowest first
 * @param {boolean} dop  whether the copy sends DSD over PCM
 * @returns {Limits | null}
 */
export const announcedLimits = (caps, device, tiers, dop) =>
  onUsbOrI2s(caps, device) ? limitsOf("usb", tiers, caps, dop) : null;

/** DSD64 at the 48k base: every 48k-family DSD rate is a whole multiple of it. */
const DSD64_48K = 64 * BASE;

/**
 * Whether a device takes 48 kHz-family DSD, from the DSD rates it announced: `yes` when one is a whole multiple of
 * 48 kHz times 64, `no` when it announced DSD rates and none is, `nothing` when it announced none.
 *
 * @param {{ dsd_rates: number[] } | null} caps  the device's announcement
 * @returns {"yes" | "no" | "nothing"}
 */
export function takes48kDsd(caps) {
  if (!caps?.dsd_rates.length) return "nothing";
  return caps.dsd_rates.some((hz) => hz % DSD64_48K === 0) ? "yes" : "no";
}

/**
 * The settings the Volume step's answers write, as the daemon's file holds them. Yes hands volume to the daemon's own
 * control: fixed volume off, range -60 to -3 dB, startup -40 dB. No fixes the volume with Auto headroom at -6 dB for
 * heavily clipped material and at -3 dB otherwise.
 *
 * @param {string} answer  `yes` or `no`
 * @param {boolean} clipped  whether the user often plays heavily clipped material
 * @param {string[]} levels  Auto headroom's values as the file writes them: off, -3 dB, -6 dB
 * @returns {Record<string, string>}
 */
export function volumeAnswers(answer, clipped, levels) {
  const [off, minus3, minus6] = levels;
  if (answer === "yes") {
    return {
      fixed_volume_enabled: "0",
      volume_fixed: off,
      volume_min: "-60",
      volume_max: "-3",
      defaults_volume: "-40",
    };
  }
  return { fixed_volume_enabled: "0", volume_fixed: clipped ? minus6 : minus3 };
}

/**
 * @typedef {object} HardwareChoice  what the Hardware step's questions answered
 * @property {boolean} gpu  whether the machine has Nvidia GPU(s)
 * @property {boolean} ecores  whether its CPU has E-cores
 * @property {{ convolution: string, resampling: string } | null} cards  the device index the user chose for each job
 *   when there are two or more cards, else null
 * @property {string} power  one GPU's rating: `none`, `low` or `high`
 */

/** What one GPU's rating switches CUDA offload to: off, convolution only, or the full offload. */
const CUDA_BY_POWER = /** @type {Record<string, string>} */ ({ none: "0", low: "convolution", high: "1" });

/**
 * The engine attributes the Hardware answers resolve to, as wizard section 4's table reads: multicore DSP is on, E-core
 * DSP follows the CPU, and CUDA offload is off without a GPU, set by the rating for one, and full offload for two or
 * more with the card the user chose for convolution and the one for resampling. The model never picks a card itself.
 *
 * @param {HardwareChoice} choice
 * @returns {Record<string, string>}
 */
export function hardwareAnswers({ gpu, ecores, cards, power }) {
  const base = { multicore: "1", ecores: ecores ? "pool" : "default" };
  if (!gpu) return { ...base, cuda: "0" };
  if (cards) return { ...base, cuda: "1", cuda_dev: cards.resampling, cuda_cdev: cards.convolution };
  return { ...base, cuda: CUDA_BY_POWER[power] ?? "0" };
}

/** The engine attributes the Hardware step writes. */
const HARDWARE_ANSWERS = ["cuda", "multicore", "ecores", "cuda_dev", "cuda_cdev"];

/**
 * The Hardware attributes an engine reading holds.
 *
 * @param {Record<string, unknown>} engine
 * @returns {Record<string, string>}
 */
export const hardwareOf = (engine) =>
  Object.fromEntries(HARDWARE_ANSWERS.filter((key) => key in engine).map((key) => [key, String(engine[key])]));

/**
 * The Volume questions a Fixed volume mode answers: adjustable only with Fixed volume off, and on Auto headroom the
 * clipped-material answer its level arrives at, -3 dB No and -6 dB Yes. No mode answers nothing.
 *
 * @param {string} mode  `off`, `auto`, `manual`, "" for none
 * @param {string} level  the Auto headroom level
 * @param {string[]} levels  Auto headroom's values as the file writes them: off, -3 dB, -6 dB
 * @returns {Record<string, string>}  the answers by question id
 */
function volumeAsks(mode, level, [, minus3, minus6]) {
  if (!mode) return {};
  const clipped =
    mode === "auto" ? /** @type {Record<string, string>} */ ({ [minus3]: "no", [minus6]: "yes" })[level] : "";
  return clipped ? { volume: "no", clipped } : { volume: mode === "off" ? "yes" : "no" };
}

/**
 * The questions a station already answers as it opens, each lit with the answer that arrives at the value it holds:
 * Volume is adjustable only with Fixed volume off, and a station on Auto headroom answers the clipped-material question
 * from its level, -3 dB No and -6 dB Yes; IPv6 is Yes for the IPv6 Discovery value and No for IPv4, and the Hardware
 * questions follow what the engine runs, a GPU when CUDA is not off and E-cores when their allocation is not off. A
 * question with nothing to read lights nothing.
 *
 * @param {{ mode: string, level: string, discovery: string, running: Record<string, string> }} held  the copy's Fixed
 *   volume mode (`off`, `auto`, `manual`, "" for none), its Auto headroom level, its Discovery value and the Hardware
 *   the engine runs
 * @param {{ ipv4: string, ipv6: string, levels: string[] }} values  the Discovery values, and Auto headroom's values as
 *   the file writes them: off, -3 dB, -6 dB
 * @returns {Record<string, string>}  the answers by question id
 */
export function openedAsks({ mode, level, discovery, running }, { ipv4, ipv6, levels }) {
  const asks = volumeAsks(mode, level, levels);
  if (discovery === ipv4 || discovery === ipv6) asks.ipv6 = discovery === ipv6 ? "yes" : "no";
  if ("cuda" in running) asks.gpu = running.cuda === "0" ? "no" : "yes";
  if ("ecores" in running) asks.ecores = running.ecores === "default" ? "no" : "yes";
  return asks;
}

/**
 * The Fixed volume mode a copy holds, "" while it holds neither Fixed volume setting. Auto headroom reads from the copy's
 * `volume_fixed`, in the form the daemon's own rule takes.
 *
 * @param {(key: string) => string} read  the copy's setting by form field
 * @param {(get: (key: string) => string) => string} modeOf  the daemon's rule over a getter
 * @returns {string}
 */
export const volumeModeOf = (read, modeOf) =>
  read("volume_fixed") || read("fixed_volume_enabled")
    ? modeOf((key) => read(key === "optimal_iso" ? "volume_fixed" : key))
    : "";

/**
 * A reading built from the parts that hold a value, in the order given, the way a step's title joins its two halves.
 *
 * @param {...string} parts
 * @returns {string}
 */
export const joined = (...parts) => parts.filter(Boolean).join(" · ");

/**
 * The label of the option `value` names in a list, else "".
 *
 * @param {{ value?: string | number, label: string }[]} list
 * @param {string | undefined} value
 * @returns {string}
 */
export const labelIn = (list, value) => list.find((o) => String(o.value) === value)?.label ?? "";

/**
 * The rate bands a station's output mode asks: the PCM band alone on PCM, the SDM band alone on SDM, both on Auto or
 * while the copy holds no mode.
 *
 * @param {string} mode  the copy's output mode, as the daemon's form names it
 * @returns {("pcm" | "sdm")[]}
 */
export const bandsAsked = (mode) => (mode === "pcm" || mode === "sdm" ? [mode] : ["pcm", "sdm"]);

/** @typedef {{ value?: string | number, label: string }[]} Menu */

/**
 * What the rail reads for Output mode and Rates: the mode's label, and the tier of each band the mode asks, joined.
 *
 * @param {(key: string) => string} read  the copy's setting, by form field
 * @param {{ modes: Menu, pcm: Menu, sdm: Menu }} menus  the modes, then each band's tiers
 * @returns {{ mode: () => string, rates: () => string }}
 */
export const formatReadings = (read, menus) => ({
  mode: () => labelIn(menus.modes, read("mode")),
  rates: () => joined(...bandsAsked(read("mode")).map((b) => labelIn(menus[b], read(`${b}_rate`)))),
});

/**
 * The label of `answer` among a question's answers, "" while it has none.
 *
 * @param {Record<string, string>} answers
 * @param {string | undefined} answer
 * @returns {string}
 */
export const answerLabel = (answers, answer) => answers[answer ?? ""] ?? "";

/**
 * Whether two answer sets hold the same entries.
 *
 * @param {Record<string, string>} a
 * @param {Record<string, string>} b
 * @returns {boolean}
 */
export const same = (a, b) => JSON.stringify(Object.entries(a).sort()) === JSON.stringify(Object.entries(b).sort());
