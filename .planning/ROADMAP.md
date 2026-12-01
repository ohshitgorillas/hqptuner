# Roadmap: HQPTuner

## Overview

Milestone v2.0.0-dev.2 is a work-in-progress cycle on `v2`: the five deferred defects (BUG-01 to BUG-05), the triaged untested behaviors in `todo.txt` (TEST-01), entries for the new "aclean" filters (FILT-01), and no trace on the visualizer effects other than the spectrum (SPEC-02). Each requirement is its own phase, in the order the owner gave them; no phase depends on another. The milestone ends with the official release of v2 to beta; phases 10 to 19 are the work the owner added toward it, phase 10 first because it repairs settings that are broken today.

## Phases

- [x] **Phase 1: Snapshots stay on their stations** - saving a snapshot to one station no longer erases it from another
- [x] **Phase 2: Modulators fit the output rate** - the picker offers only modulators the running output rate supports, and a live apply that stops playback says so
- [x] **Phase 3: HF filter lamp follows the content** - the HF filter lamp lights only for content the filter acts on
- [x] **Phase 4: Dimmed while HQPlayer is away** - the app is dimmed while HQPlayer is unavailable or disconnected
- [x] **Phase 5: Untested behaviors covered** - every behavior on `todo.txt`'s triaged untested list is covered by a test or struck
- [x] **Phase 6: aclean filter entries** - each new "aclean" filter has an entry in the shipped filter data
- [x] **Phase 7: One time base** - a single time base, shared core structures everywhere, no duplicated code
- [x] **Phase 8: Visuals stay in sync after a track starts** - the gap between what you see and what you hear holds steady after a track starts and does not change with the sample rate
- [x] **Phase 9: No trace on the other visualizer effects** - the trace shows on the spectrum only, not on Borealis or any other effect
- [x] **Phase 10: Settings show their values and choices** - every setting shows its current value and its full list of choices, and a pick stages a real change
- [ ] **Phase 11: Spectrum options above the spectrum** - some of the Spectrum options sit above the spectrum, in line with SOURCE, as on the spectrogram page
- [ ] **Phase 12: Station builder** - a station can be built from scratch through the Station builder's Overview and ten steps, and a station can be deleted there
- [ ] **Phase 13: Filter list fits in Compact** - the filter list shows whole at the Compact display format
- [ ] **Phase 14: Text stays easy to read** - every piece of text the user reads has enough contrast and a face that reads at small sizes, checked at 13-inch iPad size
- [ ] **Phase 15: Matrix page reads as one** - the matrix page shows the EQ curve, offers an N-band EQ and has a reworked Matrix engine drawer, as one coherent page
- [ ] **Phase 16: Open HQPTuner opens its own window** - Open HQPTuner from the taskbar opens the app in a window of its own that shows only HQPTuner and does not look like a browser
- [ ] **Phase 17: Discard says what it drops** - the user can tell which staged changes Discard drops
- [ ] **Phase 18: Spectrum by channel** - the spectrum switches between sum, left and right
- [ ] **Phase 19: Spectrogram scrolls smoothly at every scale** - The spectrogram scrolls as smoothly at the 1, 2 and 5 min scales as it does at 30 s.
- [ ] **Phase 20: Filter presets by source, and Modulator presets** - A Source switch puts the aclean filters on The Perfect Ten, Lifelike and Damage Control, Lemonade takes the lossy filters, and a Modulator presets popover offers the -fast, -light, -super and -ul modulators as A to D.
- [ ] **Phase 21: v2 cutover** - the v2 faceplate is the only entry, the v1 shell is deleted, the docs describe v2, and 2.0.0 is released

## Phase Details

### Phase 1: Snapshots stay on their stations

**Goal:** A user saving a snapshot to one station keeps every snapshot on every other station.

**Depends on:** Nothing

**Requirements:** BUG-01

**Success Criteria:**

1. After a snapshot is saved to one station, every snapshot another station held before the save is still on that station.
2. The saved snapshot is on the station it was saved to.

### Phase 2: Modulators fit the output rate

**Goal:** The modulator picker offers only modulators the running output rate supports, and a live apply that makes playback stop reports the stop instead of ok.

**Depends on:** Nothing

**Requirements:** BUG-02

**Success Criteria:**

1. A modulator whose minimum rate in the engine's shapers enumeration is above the running output rate cannot be picked (e.g. AHM7EC8B, which needs DSD1024 or above, while running DSD512).
2. A modulator the running output rate supports can still be picked and applied.
3. A live apply after which playback has stopped reports the stop to the user, not ok.

### Phase 3: HF filter lamp follows the content

**Goal:** The HF filter lamp is lit only while the playing content is content the selected HF filter acts on.

**Depends on:** Nothing

**Requirements:** BUG-03

**Success Criteria:**

1. The lamp stays dark on 1x content, which no HF filter acts on.
2. The lamp stays dark for a filter on content below the rates it acts on (e.g. the 50k filter on 2x content, the 2x-8x filter on 2x content).
3. The lamp lights for a filter on content it acts on.

### Phase 4: Dimmed while HQPlayer is away

**Goal:** The app is dimmed while HQPlayer is unavailable or disconnected, and undimmed once it is back.

**Depends on:** Nothing

**Requirements:** BUG-05

**Success Criteria:**

1. While HQPlayer is unavailable or disconnected, the app is dimmed.
2. Once HQPlayer is reachable again, the app is no longer dimmed.
3. Every user action still proceeds while the app is dimmed.

### Phase 5: Untested behaviors covered

**Goal:** Every behavior on `todo.txt`'s triaged "untested behaviors" list is covered by a test, or struck from the list.

**Depends on:** Nothing

**Requirements:** TEST-01

**Success Criteria:**

1. Each behavior on the list is either covered by a test that fails when the behavior breaks, or struck from the list with the owner's say-so.
2. Each new test shows a red run against a broken version of the behavior it covers.
3. No existing assertion is edited to pass.
4. `scripts/gate.sh make check` prints `exit=0`.

### Phase 6: aclean filter entries

**Goal:** The shipped filter data has an entry for each new "aclean" filter, ported from v1 with its description and simplified name.

**Depends on:** Nothing

**Requirements:** FILT-01

**Success Criteria:**

1. Every "aclean" filter the running engine enumerates has an entry in the shipped filter data, joined by name.
2. Each of those entries carries v1's description and simplified name.

### Phase 7: One time base

**Goal:** The app keeps time on one time base. Every conversion between samples, milliseconds and wall time has a single home in a shared core structure, and every caller, production and test alike, uses it. Duplicated code is not allowed anywhere.

**Depends on:** Nothing

**Success Criteria:**

1. One shared core structure owns the time base and every conversion between samples, milliseconds and wall time; no other code computes one.
2. Every caller uses that structure: the feed store, the playhead, the meter loop, the painters, and the test contracts (`world.js`, `schedules.js`, the probes).
3. No logic is duplicated: wherever two places derive the same value, both use one shared structure.
4. Two derivations of the same instant always give the same number, bit for bit, so exact tests hold without tolerance.

### Phase 8: Visuals stay in sync after a track starts

**Goal:** After a track starts, the visuals keep the same lag behind the sound that they hold for the rest of the track, whatever the track's sample rate.

**Depends on:** Phase 7

**Bug:** When a track starts, the player works through the first stretch of music faster than real time, so the visuals set their lag behind the sound during that rush and never correct it afterward, and because the size of the rush depends on the track's sample rate, the gap between what you see and what you hear changes every time the rate changes (this is the most likely cause and has not yet been confirmed on the live system).

**Success Criteria:**

1. The lag between the visuals and the sound, once a track has started, matches the lag later in the same track, and is not fixed by the opening rush.
2. Tracks at different sample rates show the same lag between the visuals and the sound.
3. The cause is confirmed or refuted on the live system before a fix is planned against it.

### Phase 9: No trace on the other visualizer effects

**Goal:** The trace is drawn on the spectrum only, and on none of the other visualizer effects, such as Borealis.

**Depends on:** Nothing

**Requirements:** SPEC-02

**Success Criteria:**

1. Borealis and every other visualizer effect except the spectrum draw no trace.
2. The spectrum still draws its trace.

### Phase 10: Settings show their values and choices

**Goal:** Every setting shows its current value and its full list of choices, and picking one stages a real change.

**Depends on:** Nothing

**Bug:** Three faults in what the server sends the page, found in `.planning/debug/empty-option-lists.md`. The lists of choices for Rate conversion, Remodulator structure and PCM rate conversion are read from HQPlayer and never sent on, and the page looks for them in a place nothing fills. Number settings whose limits come from HQPlayer without a step, Channels and DAC bits among 22, are left out altogether (seen on the 6.0.4 form, not yet on the live one). Output mode is sent as HQPlayer's index while the control's choices are named `pcm`, `sdm` and `auto`.

**Success Criteria:**

1. Rate conversion, Remodulator structure and PCM rate conversion each list the choices HQPlayer offers, with the current one shown.
2. Channels switches between Stereo, 5.1, 7.1 and Manual, and DAC bits shows its value and can be changed.
3. Every setting HQPlayer gives limits for shows, the volume limits, startup volume, buffer time and channel offset among them; what a missing step means is settled with the owner before planning.
4. Output mode shows the mode in force, and picking the mode already in force offers nothing to apply.
5. No setting the page shows is missing from what the server sends; a setting the server cannot read is named, not silently dropped.
6. The tests meet HQPlayer's real form, so a form without a step can no longer pass unnoticed.

### Phase 11: Spectrum options above the spectrum

**Goal:** Some of the Spectrum options sit above the spectrum, in line with SOURCE, the way the spectrogram page carries its options.

**Depends on:** Nothing

**Success Criteria:**

1. Range and Frequency span show above the spectrum on the same line as SOURCE at every size; Meters, Levels floor and VU reference join them where the line holds them and sit in Display where it does not.
2. Each moved option does what it did where it was, and shows in one place only.
3. The options not named stay where they are today.
4. The line fits at Compact, Normal and Expanded without wrapping or clipping.

### Phase 12: Station builder

**Goal:** A user can build a station from scratch in the Station builder, change one, and delete one, as `docs/spec/faceplate.md` "Station builder" describes it.

**Depends on:** Nothing

**Requirements:** STAT-01, STAT-02

**Success Criteria:**

1. The header's Station builder opens the Overview, and the rail reaches each of the ten steps in any order, each showing its answer or `Skipped`.
2. A station built from scratch and saved appears in the station picker and loads with the answers given.
3. The NAA bring-up, IPv6 detection, USB listings, Connection check and 48k-family DSD check each run against the daemon only when it is idle, restore what they change and verify by readback.
4. Delete removes a station and is never offered for the loaded station.
5. Saving the loaded station, or new Hardware answers, says what the restart costs and then does it.
6. Every line of copy is owner-approved; none ships marked DRAFT.

### Phase 13: Filter list fits in Compact

**Goal:** At the Compact display format the filter list shows whole, with nothing cut off and nothing to scroll.

**Depends on:** Nothing

**Report:** The owner sees the filter list not quite fitting at Compact (1133×744); by how much, and on which filter list, has not yet been measured.

**Success Criteria:**

1. At Compact, every filter picker's list shows all its entries inside the sheet, with no entry clipped and no scrolling.
2. At Normal and Expanded the filter list is laid out as it is today.
3. Every row of the list stays the same height and type size as today; the fit does not come from shrinking text.

### Phase 14: Text stays easy to read

**Goal:** Every piece of text the user reads in v2 is easy to read at a glance, on a 13-inch iPad as much as on a desktop, without giving up the v2 look.

**Depends on:** Nothing

**Feedback:** A user who saw the v2 screenshots found v1's font and colors easier to read and to focus on, and expects it to matter more with more information on a 13-inch iPad screen. Against v1, v2 adds a condensed face (Saira Extra Condensed) and two ink tiers dimmer than v1's dimmest text (`--ink-3`, `--ink-4`); where each is used has not yet been audited.

**Success Criteria:**

1. Every piece of text the user reads has a contrast of at least 4.5:1 against the surface it sits on. Lettering that is dim on purpose to show an unlit or unavailable state is listed, not silently exempt.
2. No label, value, caption or body text is set in the condensed face; it stays on large display text only, with the cut-off size fixed before planning.
3. Every tab is checked at 13-inch iPad size, in both orientations, and the owner confirms the result by eye.
4. The v2 look stays: same accent, same surfaces, no new setting.

### Phase 15: Matrix page reads as one

**Goal:** The matrix page reads as one coherent page, fit for the v2 beta: what the matrix does to the sound is visible, an EQ can be built on the page, and the Matrix engine drawer earns its place.

**Depends on:** Nothing

**Report:** The owner finds the page lacking coherence and cohesion: the EQ curve is shown nowhere, there is no N-band EQ, and the Matrix engine drawer is bland. The list is the owner's examples, not the whole of it; the full list is fixed before planning, and the phase is split if it holds more than one result.

**Success Criteria:**

1. The EQ curve in force is shown on the matrix page.
2. An N-band EQ can be built and changed on the matrix page, and its curve is the one shown.
3. The Matrix engine drawer is reworked to a design the owner approves.
4. Every further item on the owner's list, fixed before planning, is done.
5. The owner confirms by eye that the page reads as one.

### Phase 16: Open HQPTuner opens its own window

**Goal:** "Open HQPTuner" from the taskbar opens the app in a window of its own: it does not look like a browser and shows nothing but HQPTuner. Opening the app in Firefox or any other browser stays possible.

**Depends on:** Nothing

**Requirements:** PKG-01

**Success Criteria:**

1. In each packaged build that offers "Open HQPTuner", clicking it opens the app in a window of its own, with no address bar, tabs or other browser controls.
2. That window never shows anything but HQPTuner; nothing in it leads to another page.
3. The app does not open as a window or tab of the default browser.
4. The app still opens in any browser the user points at its address.
5. Clicking "Open HQPTuner" again while that window is open brings it forward rather than opening a second one.

### Phase 17: Discard says what it drops

**Goal:** Before discarding, the user can tell which staged changes Discard drops.

**Depends on:** Nothing

**Requirements:** HOLD-01

**Success Criteria:**

1. Wherever Discard is offered, the staged changes it would drop are named.
2. What is named matches what Discard then drops, no more and no less.
3. Discard still proceeds on the click; nothing is added that blocks it.

### Phase 18: Spectrum by channel

**Goal:** The user can switch the spectrum between sum, left and right.

**Depends on:** Nothing

**Requirements:** SPEC-01

**Success Criteria:**

1. The spectrum offers sum, left and right, and shows the one picked.
2. Left and right each show that channel alone; sum shows what the spectrum shows today.
3. The pick holds across tracks.

### Phase 19: Spectrogram scrolls smoothly at every scale

**Goal:** The spectrogram scrolls as smoothly at the 1, 2 and 5 min scales as it does at 30 s.

**Depends on:** Nothing

**Bug:** The spectrogram scrolls smoothly only at the 30 s scale. At 1, 2 and 5 min it skips and looks bad. The owner suspects aliasing; the cause is not yet found.

**Success Criteria:**

1. At the 1, 2 and 5 min scales the spectrogram scrolls without skips, as it does at 30 s.
2. The picture at the 1, 2 and 5 min scales shows none of the artifacts the owner sees today, judged by the owner's eyes at the hand-back.
3. The 30 s scale scrolls as it does today.
4. The cause is found and named before the fix is planned.

### Phase 20: Filter presets by source, and Modulator presets

**Goal:** Filter presets asks one thing about the source, original or converted, and loads the aclean filters on The Perfect Ten, Lifelike and Damage Control when it is original. The lossy filters get a preset of their own, Lemonade. A Modulator presets popover offers the `-fast`, `-light`, `-super` and `-ul` modulators as A to D, with no word on load, so that people try all four.

**Depends on:** Phase 6

**Copy (owner-approved, verbatim):**

- Source switch, label and positions: "Source", "Original", "Converted".
- Source switch, blurb, ending in a link that reads "huh?": "Original uses adaptive filters for content that hasn't been through intermediate rate conversion."
- The text the "huh?" link opens, four paragraphs:
  - "These special filters target aspects of the analog-to-digital conversion process in an adaptive way. They are optimal when the content is in its original format; that is, it hasn't been pre-upsampled or downsampled."
  - "If you're listening to a hi-res streaming service like Tidal or Qobuz and the content isn't fake hi-res (whose content stops at ~22-24 kHz), use Original."
  - "If you're listening to content you know has been downsampled to CD quality from hi-res, or CD quality content that's been forced into a hi-res container, use Converted."
  - "If you don't know, start with Original."
- Lemonade: emoji 🍋, title "Lemonade", description "Optimized for lossy material like MP3 and MQA... because sometimes, that's all life gives you."
- Modulator presets, letters: A is `-fast`, B is `-light`, C is `-super`, D is `-ul`.

**Open, the owner's, fixed before planning:**

- What Modulator presets shows at DSD1024 and above, and 4-bit against 8-bit there. It waits on the HQPlayer developer's reply.
- The Modulator presets blurb. The working text is the one in the owner's email to the HQPlayer developer; the final text waits on the same reply.

**Success Criteria:**

1. A Source switch, Original or Converted, heads The Perfect Ten, Lifelike and Damage Control in Filter presets, and belongs to those three rows alone.
2. At Original, The Perfect Ten loads `poly-sinc-aclean-gauss`, Lifelike loads `poly-sinc-aclean-ext2` and Damage Control loads `poly-sinc-aclean-xtr`, each on both 1x and Nx, and none of the three offers Emphasis.
3. At Converted, each of the three loads what it loads today for lossless material, Emphasis included.
4. Each of the three rows names the filter it will load at the switch's position.
5. Moving the switch while one of the three is running changes the running filters to that preset's other side at once. Moving it while anything else is running changes nothing in the engine.
6. The switch shows the side the engine is running when one of the three is running, and otherwise where the user left it. It rests at Original until the user moves it.
7. Lemonade is a preset of its own. It loads `poly-sinc-mqa/mp3-lp` at Space and `poly-sinc-mqa/mp3-mp` at Transients, on both 1x and Nx.
8. The Perfect Ten, Lifelike and Damage Control no longer have lossy positions, and the Material text is gone.
9. The Shaping header carries a Modulator presets button while the chain in force is SDM below DSD1024.
10. The Modulator presets popover shows its blurb, four rows lettered A to D and a "Pick for me!" button, and says nothing about load.
11. A pick loads that letter's modulator: in the running modulator's order when that is fifth or seventh, otherwise fifth order when the DAC chip answer is ESS Sabre and seventh order when it is not; the `512+fs` name at DSD512 and the plain name at DSD256 and below.
12. The lit row is the letter whose modulator is running, in either order and either rate variant. A running modulator outside those lights no row.
13. "Pick for me!" loads one of the letters that is not running, at random.
14. Every text above reads exactly as the owner's copy.

### Phase 21: v2 cutover

**Goal:** The v2 faceplate is the only entry, nothing of the v1 shell remains, the docs describe v2, and 2.0.0 is released.

**Depends on:** Phases 10 to 20

**Requirements:** CUT-01

**Success Criteria:**

1. The v2 faceplate is the only entry to the app.
2. The v1 components, CSS, LIVE and METER modes and their tests are deleted, and `make check` is green without them.
3. `README.md` and the bug-report directions in `CONTRIBUTING.md` describe the v2 shell.
4. Release 2.0.0 is cut, with the changelog written by the owner.
5. v2 is released to beta.
