// The Station builder's copy.
// Plain data: no imports, no behavior beyond the string choices.
// The screen copy is the setup wizard's, character for character, with its word for a saved setup read as station.
// A line the agent writes ships only as the owner's approved wording, character for character.

/** @typedef {import("../../../model/builders/builder.js").Line} Line */
/**
 * @typedef {string | { b: string } | { i: string } | { code: string } | { href: string, text: string } | { here: string }} Part
 *   one run of a paragraph: plain, bold, italic, code, a link out, or the link that opens the NAA bring-up in place
 */
/** @typedef {Part[]} Para  a paragraph, as its runs */

/** The Station builder's titles, labels and questions. */
export const STATION_COPY = {
  title: "Station Builder",
  close: "Close Station Builder",
  noun: "Station",
  newLabel: "New station",
  overview: "Overview",
  name: "Name",
  remove: "Delete",
  holds: "What this station holds",
  matrix: "Matrix profiles",
  scratch: "Start from scratch",
  change: "Change something",
  discard: "Discard",
  save: "Save",
  confirm: "Confirm",
  cancel: "Cancel",
  noName: "Enter a name first",
  /** @param {string} n */
  overwrite: (n) => `Station "${n}" already exists. Overwrite it?`,
  /** @type {Record<Line, string>} */
  state: {
    restarts: "Unsaved changes. Saving restarts the engine.",
    dirty: "Unsaved changes.",
    live: "Saved. Running now.",
    saved: "Saved.",
  },
  /** @param {string} n */
  deleteQuestion: (n) => `Delete station "${n}"? Its snapshots and listening mode go with it. This cannot be undone.`,
  restartNotice: "Building a station restarts the engine several times. We recommend stopping playback first.",
  back: "Back",
  next: "Next",
  review: "Review",
  /**
   * @param {number} n
   * @param {number} t
   */
  stepOf: (n, t) => `Step ${n} of ${t}`,
  /** The Overview's greeting: the owner's three paragraphs on what the builder is for. */
  greeting: [
    "The Station Builder offers a guided approach to building a station (or \"profile\" in the HQPlayer's official parlance). This is a collection of settings that tell HQPlayer how to get the music to your DDC, streamer, or DAC: the device it's streaming to, how it streams that music, and in what format. People who only have one working HQPlayer-capable setup don't need to fuss with this; people who need to switch between, e.g., living room and den setups, or separate speaker and headphone rigs, should set up a station for each.",
    'Unlike sound-shaping settings, many of these options have "correct" answers. The Station Builder helps you figure out those answers and stores them for use again later.',
    "None of these choices are binding: everything can be re-configured later.",
  ],
  /** The first two paragraphs of the wizard's section 1: the first opens the Name step, the second (Combo) sits on Backend. */
  intro: /** @type {Para[]} */ ([
    [
      "We'll start by defining your stations, their devices, and backends. Stations are collections of settings applied all at once, useful for switching between different device endpoints/setups, e.g., a headphone rig in a home office versus a speaker rig in the living room, or going from living room to den setups. The \"backend\" setting determines how the 1s and 0s arrive at that station's endpoint, i.e., via direct connection (ALSA) or over your home network (NAA).",
    ],
    [
      "While you can set up any number of endpoints/stations in this wizard, it only supports configurations that stream to one device at a time. If your target is multiple endpoints ",
      { i: "at once" },
      " (HQPlayer's \"Combo\" backend), you'll need to configure that yourself.",
    ],
  ]),
  /** Each step: its title on the rail and its question as the guide line. */
  steps: /** @type {Record<string, { title: string, guide: string | Para }>} */ ({
    name: { title: "Name", guide: 'Give this station a name, e.g., "living room speakers".' },
    backend: {
      title: "Backend",
      guide:
        "How is the music getting from HQPlayer to your DAC? This determines the backend type for this station: ALSA (advanced Linux sound architecture) or NAA (network audio adapter).",
    },
    device: { title: "Device", guide: "Select the device for this station from the list." },
    usb: {
      title: "USB listings",
      guide:
        "Using a DDC or transport before your DAC and connecting it to the DAC over USB generates two device listings for the same hardware, but only one of them actually works (produces sound). To ensure you actually hear music once you press Play, we need to figure out which of those listings is correct.",
    },
    connection: {
      title: "Connection",
      guide: [
        "How does your DAC receive its input signal from HQPlayer? If you use a separate streamer, DDC, or transport, how does ",
        { i: "that" },
        " send the signal to your DAC?",
      ],
    },
    mode: {
      title: "Output mode",
      // DRAFT
      guide: "Which format should HQPlayer send to your DAC: PCM, SDM (DSD), or Auto?",
    },
    rates: { title: "Rates", guide: "Here's what your hardware supports:" },
    bits: {
      title: "DAC bits · Gain",
      guide:
        "If you're planning on outputting PCM, especially on a DAC with R-2R ladder topology, you'll want to find the \"DAC bits\" setting. This tells HQPlayer where the noise floor of your DAC is so that it can apply dithering correctly.",
    },
    volume: {
      title: "Volume",
      guide:
        "Do you plan on using HQPlayer/HQPTuner for volume control for this station, or using a different means of volume control?",
    },
    hardware: {
      title: "Hardware",
      guide: "Does your hardware have either of the following?",
    },
  }),
  /** The wizard's tips, beside Matrix profiles on the Overview, and its line on a device that is not up yet, whose `here` opens the bring-up. */
  nameTips: /** @type {Para} */ ([
    { b: "HQPTuner Tips" },
    ': if you are adding a headphone setup with multiple headphones, each with a distinct EQ profile, you can add those later as separate "matrix profiles" under the same station. There\'s no need to create a different station per headphone/EQ profile.',
  ]),
  deviceLine: /** @type {Para} */ ([
    "If the device isn't plugged in and/or powered on yet, do that now, give it a minute to boot up, and click Next. Or, see the instructions for setting up a network endpoint ",
    { here: "here" },
    ".",
  ]),
  /** The Backend step's two answers, the wizard's, each over the backends it covers. */
  backends: {
    direct: {
      // DRAFT
      label: "My HQPlayer device outputs directly to my DAC or DDC",
      sub: "ALSA, CoreAudio, WASAPI/ASIO",
    },
    network: {
      // DRAFT
      label: "HQPlayer streams to this endpoint over my home network",
      sub: "Network Audio Adapter (NAA)",
    },
  },
  /** The direct answer's question where the daemon offers both WASAPI and ASIO, and the owner's line under it. */
  driver: {
    // DRAFT
    question: "Which Windows audio driver does your DAC use?",
    answers: { wasapi: "WASAPI", asio: "ASIO", unknown: "I don't know" },
    note: "Selecting 'I don't know' chooses WASAPI, which works with everything. Only certain devices support ASIO.",
  },
  /** The Device step: the owner's two paragraphs beside the well, the well's label, and the include box's. */
  deviceMore: [
    "If you see multiple ambiguous listings and can't tell which is correct, e.g., if you have two Holo Reds but can't tell which you need right now, power the other(s) down and click Refresh devices so that only the one you want is left.",
    "If there is only one physical device but you see multiple listings, select both and we'll disambiguate them in a minute. This is common for setups with a separate DDC or streamer which connects to the DAC over USB.",
  ],
  checkFailed: "The check failed: ",
  listings: "Devices",
  include: "Include",
  noListings: "No devices listed.",
  refresh: "Refresh devices",
  refreshing: "Refreshing...",
  naaTrigger: "Network Audio Adapters ›",
  /** The NAA bring-up, the wizard's section 1.2 whole. */
  bringUp: {
    lead: "Network Audio Adapters (NAAs) come in three flavors:",
    flavors: /** @type {Para[]} */ ([
      [
        { b: "NAA OS" },
        ": Download the latest NAA OS image from ",
        { href: "https://signalyst.com/bins/naa/", text: "Signalyst's website" },
        ", flash it onto an SD card (or whatever the device uses for a boot drive/OS storage), and let the endpoint device boot that directly.",
      ],
      [
        { b: "Built-in" },
        ": the device features an HQPlayer NAA plugin or mode which is enabled through its native settings. Consult your device's manual.",
      ],
      [
        { b: "DIY" },
        ": the ",
        { code: "networkaudiod" },
        " package, also available directly from ",
        { href: "https://signalyst.com/bins/naa/", text: "Signalyst" },
        ".",
      ],
    ]),
    tip: /** @type {Para} */ ([
      { b: "HQPTuner Tips" },
      ": The NAA OS is highly optimized; use it whenever possible unless you also want to use non-HQPlayer sources.",
    ]),
    refresh:
      "Once the NAA is connected to the network, booted up, and ready, click Refresh devices and make sure it's there. If you see multiple ambiguous listings, don't worry, we'll sort that out later. If you don't see the device at all, you'll need to figure out why it's not appearing before proceeding.",
    critical: "CRITICAL: READ THIS",
    firewall: /** @type {Para} */ ([
      "HQPlayer ",
      { i: "will" },
      " fail to find NAAs in the presence of a firewall. The HQPlayer host system's firewall must be disabled or removed entirely.",
    ]),
    commands: /** @type {Para[]} */ ([
      ["On Debian or Ubuntu Server: ", { code: "sudo systemctl stop ufw && sudo systemctl disable ufw" }],
      ["On Fedora: ", { code: "sudo systemctl stop firewalld && sudo systemctl disable firewalld" }],
    ]),
    fallback: /** @type {Para} */ ([
      "If that doesn't work, try ",
      { code: "sudo apt remove ufw" },
      " or ",
      { code: "sudo dnf remove firewalld" },
      " respectively.",
    ]),
  },
  /** The IPv6 row: the wizard's question and answers, its Start and Skip, and the line it prints for each verdict. */
  ipv6: {
    question:
      "Does your home LAN use IPv6 addressing? This determines whether HQPlayer uses IPv6 to discover and stream to NAAs.",
    answers: { yes: "Yes", no: "No", unknown: "I don't know" },
    start: "Start",
    skip: "Skip",
    detect:
      "HQPTuner will detect whether your LAN can use IPv6 for NAA discovery by checking whether the device remains visible with IPv6 support engaged. This will restart the daemon once or twice.",
    skipHint: "If you'd rather skip this, click Skip below to stick with IPv4. Otherwise, click Start.",
    running: ["Restarting the daemon with IPv6 enabled...", "Verifying NAA endpoint visibility..."],
    confirmed: "Confirmed! IPv6 works.",
    yesRunning: "Enabling IPv6 and confirming the NAA remains visible...",
    yesGot: "Got it.",
    yesFailed:
      "That didn't work. Let's leave IPv6 off for now. Don't worry: this won't affect performance at all, only how HQPlayer discovers and talks to the NAA.",
    failed:
      "Either this device or your home LAN doesn't seem to support IPv6. Don't worry: this doesn't affect performance at all, only how HQPlayer discovers and talks to this NAA.",
  },
  /** The USB listings step: the wizard's instruction and button, and the lines for each verdict, as D-02 reads them. */
  usb: {
    instruction: "First, unplug the USB cable feeding the DAC or turn the DAC off, then click Disambiguate.",
    button: "Disambiguate",
    running: "Please hang tight while HQPTuner finds the device listing that disappeared...",
    found: "Got it! Saved. Plug the DAC back in and click Next.",
    /** @param {string} why */
    failed: (why) =>
      `HQPTuner wasn't able to disambiguate which device is correct, since ${why}. You'll need to experiment later: load each device and try to play content back. The one that produces sound is (obviously) correct.`,
    bothGone: "both devices disappeared",
    neitherGone: "neither device went down",
  },
  /** The Connection step: the owner's three answers, each a label over a line, and the lines the 48k-family check prints. */
  connection: {
    answers: {
      usb: { label: "USB or I2S/IIS", sub: "Up to 32x PCM or DSD2048, pending device limitations." },
      coax: { label: "S/PDIF coaxial", sub: "Up to 4x PCM or DSD64 via DoP." },
      toslink: { label: "S/PDIF Toslink", sub: "Up to 2x PCM" },
    },
    running: "Checking whether your hardware supports 48kHz-family DSD rates...",
    got: "Got it.",
    checking: "Checking which rates your hardware announces...",
    check: "Check",
  },
  /** The Rates step: the block of what the hardware supports, and the wizard's note on a transport or DDC. */
  rates: {
    block: ["PCM", "SDM", "48kHz DSD", "DAC bits", "PCM gain compensation (only when native DSD is possible)"],
    note: "If you're using a separate transport or DDC, confirm these limits with your DAC's manual to avoid your transport sending a rate that your DAC can't parse. If the real limits are lower than those above, change them now.",
  },
  /** The DAC bits and gain paragraphs, with the known values the wizard lists. */
  bits: {
    known: "Known good DAC bits values (from the HQPlayer manual):",
    values: [
      "Holo Audio Cyan 2, Spring, Spring 2, Spring 3, May: 20",
      "Denafrips: 19",
      "LAiV Harmony DAC, Harmony μDAC: 18",
      "Schiit Bifrost 2/64, Gungnir 2, Yggdrasil LIM (DAC8812): 16",
    ],
    gain: "Finally, if you plan on switching between PCM and DSD, you'll want to set PCM Gain Compensation so that the levels are even. A table in the HQPlayer manual (p. 16) shows levels for common DACs. If you can't find yours, leave it at 0dB for now.",
  },
  /** The Volume step: the wizard's warning, the clipped-material question and its answers, and its two hints. */
  volume: {
    warning:
      "Fair warning: there will always be a delay between HQPlayer controls and playback, including volume changes. This delay can be mitigated with careful configuration, but if instant volume changes are critical for you, skip this.",
    answers: { yes: "Yes", no: "No" },
    /** What the step reads in the rail and on the Overview: Yes, and No with the level it fixes. */
    reading: {
      adjustable: "Adjustable",
      /**
       * `Fixed, −3 dB` is the owner's wording; the same form at −6 dB and at a Manual level is a proposal.
       *
       * @param {string} level
       */
      // DRAFT: the −6 dB and Manual readings
      fixed: (level) => `Fixed, ${level}`,
    },
    clipped: "Do you frequently listen to heavily clipped material?",
    clippedAnswers: { yes: "Yes (-6dB auto headroom/optimal ISO)", no: "No (-3dB auto headroom/optimal ISO)" },
    hint1: /** @type {Para} */ ([
      { b: "HQPTuner Hint 1" },
      ": The output level's absolute ceiling should be -3dB to prevent clipping during resampling.",
    ]),
    hint2: /** @type {Para} */ ([
      { b: "HQPTuner Hint 2" },
      ": Think about giving HQPlayer's volume control an honest shot. It's not your typical digital volume knob.",
    ]),
    more: "… see more",
    hint2More: /** @type {Para[]} */ ([
      [
        "Traditional audiophile wisdom says that digital volume controls are bad (they drop significant bits, and therefore quality, to achieve volume decreases) and that volume should be adjusted as far up the chain as possible. That is ",
        { i: "not" },
        " the case with HQPlayer's internal volume control, which never sees a quality loss at any level. Furthermore, consider the following:",
      ],
      [
        { b: "Perfect channel matching" },
        ": Traditional analog volume potentiometers have small mismatches across their range between the left and right channels, which, when audible, leads to blurred imaging (stepped knobs and R-2R ladder-based volume control which use matched resistors per step are exempt from this). Digital volume control, on the other hand, is always perfectly matched. Turn your analog volume knob up all the way (at which point it is very likely well matched) and use HQPlayer for volume control, and you might be surprised at how much better the soundstage is!",
      ],
      [
        { b: "Volume adaptive loudness" },
        ": This feature accounts for the fact that our hearing itself is non-linear: lower frequencies get quieter than the midrange as the volume goes down. Loudness therefore boosts bass (and optionally treble) to keep music ",
        { i: "sounding" },
        " linear regardless of the listening level. It needs calibrated to your setup's gain and your own hearing, but once it's dialed in, you may be surprised by how much more satisfying low-volume listening can be, which is better for your hearing in the long run.",
      ],
    ]),
  },
  /** The Hardware step: the wizard's intro and tips, its questions and answers. */
  hardware: {
    intro: "In this section, we're going to generate some first-pass hardware acceleration settings.",
    tips: /** @type {Para} */ ([
      { b: "HQPTuner Tips:" },
      " Depending on your goals and the available processing power, further optimization may be required. For power users without top-of-the-line hardware, it will take some tweaking beyond what the wizard can do to truly maximize performance. You'll find these settings under the System tab.",
    ]),
    has: ["Nvidia GPU(s)", "A CPU with E-cores"],
    two: /** @type {Para} */ ([
      "Do you have two Nvidia GPUs? If yes, enter their indices below (run ",
      { code: "nvidia-smi" },
      " on the host machine).",
    ]),
    twoAnswers: ["More powerful card:", "Less powerful card:", "Both cards are identical"],
    power: "How would you rate your Nvidia GPU's power?",
    powerAnswers: [
      "don't bother (no CUDA offloading)",
      "low (convolution only)",
      "moderate to high (convolution + resampling)",
    ],
  },
};
