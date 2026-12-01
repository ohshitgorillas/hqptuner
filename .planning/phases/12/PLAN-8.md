---
phase: 12
plan: 8
depends_on: [1, 2, 3, 4, 5, 6, 7]
requirements:
  - STAT-01
  - STAT-02
files:
  - hqptuner/static/components/faceplate/builders/StationOverview.js
  - hqptuner/static/store/faceplate/builders/station.js
  - hqptuner/static/css/builder.css
  - tests/js/components/faceplate-builders/station.test.js
  - hqptuner/static/store/faceplate/builders/station-data.js
  - .filepawl.toml
  - hqptuner/static/components/faceplate/builders/StationRates.js
  - hqptuner/static/components/faceplate/builders/StationHardware.js
  - hqptuner/static/components/faceplate/builders/StationSteps.js
  - hqptuner/static/components/faceplate/builders/StationChecks.js
  - hqptuner/static/components/faceplate/builders/StationDevice.js
  - hqptuner/static/components/faceplate/builders/StationBuilder.js
  - tests/js/components/faceplate-builders/station-steps.test.js
  - tests/js/components/faceplate-builders/station-device.test.js
  - tests/js/components/faceplate-builders/station-rates.test.js
  - tests/js/components/faceplate-builders/station-hardware.test.js
  - tests/js/components/faceplate-builders/builder.test.js
  - docs/spec/faceplate.md
  - hqptuner/static/model/builders/station.js
  - tests/js/model/builders/station.test.js
  - tests/js/store/faceplate-builders/station.test.js
  - hqptuner/static/store/faceplate/builders/station-checks.js
  - hqptuner/static/store/faceplate/builders/profile-data.js
  - hqptuner/static/components/faceplate/Header.js
  - hqptuner/static/lib/api.js
  - hqptuner/api/routes/stations.py
  - hqptuner/core/checks/limitchecks.py
  - tests/js/store/faceplate-builders/station-checks.test.js
  - tests/api/errors/test_station_check_routes.py
  - tests/core/test_dsd48_check.py
  - docs/spec/api.md
  - docs/spec/openapi.json
---

# Phase 12: Station builder - Plan 8: The Overview whole, the copy approved, the hand-back

## Goal

A user can build a station from scratch in the Station builder, change one, and delete one, as `docs/spec/faceplate.md` "Station builder" describes it. This plan completes the Overview, lands the owner's approved copy with no line left marked DRAFT, and puts the whole builder in front of the owner against the live daemon.

## Must be true when done

- The Overview shows the owner's greeting beside the chain picture with Volume and Output lit, what the station holds with `›` to each step, then Matrix profiles with `›` to the Profile builder.
- Start from scratch opens a New station at its first step; Change something opens the shown station's first step.
- Every line of builder copy is the owner's approved wording, and no builder line is marked DRAFT.
- Every Station builder page fits at every plate format, the DAC bits page and the Overview among them.
- Connection comes before USB listings and coax or Toslink skips USB listings.
- A station opens with Connection answered when its device announced a PCM rate above 4x, with the Volume, IPv6 and Hardware answers lit from what it already holds, and with every step's answer read in the rail and on the Overview.
- At the hand-back URL the owner builds a station from scratch, changes one, renames one and deletes one against the live daemon, and the five checks run on tap.

## Context

- Locked: D-17 (the Profile builder's grammar), D-19 (copy verbatim, no line ships marked DRAFT), D-10 (no Delete on the loaded station), D-01, D-05.
- Patterns: `ProfileOverview.js` `holds`, `holdRow`, `chainPicture` (with `store/faceplate/chain.js` `railStages` and `railNow`), the foot's Start from scratch and Change something.
- The owner's approval is the gate for Task 3: agent copy is a proposal until signed off, character for character (`copy-rules`). Utility strings (button text, units, option names) do not need sign-off; prose, titles, captions, cost lines, hints and questions do.
- Out of scope: any `CHANGELOG.md` entry (the v2 changelog is the owner's alone); `docs/spec/wizard/wizard.md`'s §1.5 wording (D-02 records the owner's correction; editing the wizard spec is not in this phase's scope); reviewers (owner-commissioned only).
- `.claude/task-check.sh` runs `make check`, rebuilds `hqptuner:dev` and health-checks `:8090`; it pins most of the 18 cores for several minutes. Say so before it runs.

## Tasks

### Task 1: The Overview's intro, chain picture and holds

- **Files:** hqptuner/static/components/faceplate/builders/StationOverview.js, hqptuner/static/css/builder.css, tests/js/components/faceplate-builders/station.test.js
- **Reads:** hqptuner/static/components/faceplate/builders/ProfileOverview.js#holds, hqptuner/static/components/faceplate/builders/ProfileOverview.js#chainPicture, hqptuner/static/store/faceplate/chain.js#railStages, docs/spec/faceplate.md, docs/spec/design-system.md
- **Decisions:** D-17
- **Action:** Component tests first, run red. Behavior: the Overview shows the wizard's intro (Plan 6's copy) beside the chain picture, whose Volume and Output stages read lit as the station's part; under the intro, what the station holds, one row per step with its answer or `Skipped` and `›` opening that step. Follow `ProfileOverview.js` and its classes; `builder.css` only where they do not fit.
- **Verify:** `scripts/gate.sh node --import ./tests/js/support/vendor-resolve.js --test tests/js/components/faceplate-builders/station.test.js` prints `exit=0`, and the new tests fail against Plan 7's tree. Testing scope: Volume and Output lit and no other stage, a hold's `›` opening its step; stop there.

### Task 2: The Overview's ways in: Matrix profiles, Start from scratch, Change something

- **Files:** hqptuner/static/components/faceplate/builders/StationOverview.js, hqptuner/static/store/faceplate/builders/station.js, hqptuner/static/css/builder.css, tests/js/components/faceplate-builders/station.test.js
- **Reads:** hqptuner/static/components/faceplate/builders/ProfileOverview.js#foot, hqptuner/static/store/faceplate/view.js#showBody, hqptuner/static/store/faceplate/builders/profile.js#scratch, docs/spec/faceplate.md, docs/spec/design-system.md
- **Decisions:** D-17, D-05, D-10
- **Action:** Component tests first, run red. Behavior: under what the station holds, Matrix profiles, whose `›` swaps the body to the Profile builder (`showBody("profile")`); the foot gains Start from scratch (opens the New station, D-05's base, at the first step) and Change something (opens the shown station's first step), ahead of Plan 1's Delete and Plan 3's Discard and Save. Follow `ProfileOverview.js` and its classes; `builder.css` only where they do not fit.
- **Verify:** `scripts/gate.sh node --import ./tests/js/support/vendor-resolve.js --test tests/js/components/faceplate-builders/station.test.js` prints `exit=0`, and the new tests fail against Task 1's tree. `scripts/gate.sh .venv/bin/pytest -m e2e tests/e2e/fit/test_views_fit_every_format.py` prints `exit=0`. Testing scope: Matrix profiles swapping to the Profile builder, Start from scratch landing on New at Name, Change something landing on the shown station at Name; stop there.

### Task 3: The owner approves the builder's copy and no line stays marked DRAFT

- **Files:** hqptuner/static/store/faceplate/builders/station-data.js, hqptuner/static/components/faceplate/builders/StationRates.js, hqptuner/static/components/faceplate/builders/StationHardware.js
- **Reads:** hqptuner/static/store/faceplate/builders/station-data.js, docs/spec/wizard/wizard.md, .claude/skills/copy-rules/SKILL.md
- **Decisions:** D-19, D-02
- **Action:** Load `copy-rules`. Put every line in `station-data.js` that carries a `// DRAFT` mark before the owner as a short list, each with where it shows and, for the corrected USB listings lines, the wizard's original beside it and the D-02 reason; list separately the wizard lines where `preset` became `station` and the silent "possbile" fix, so the owner sees every change to the wizard's wording. Land the owner's approved wording character for character, then remove every DRAFT mark. A line the owner rejects without new wording stays out of the build and the task stays open; nothing ships marked.
- **Verify:** human-verify: the owner's approval of each listed line, in their own words, is quoted in the task's commit message body. `grep -c "DRAFT" hqptuner/static/store/faceplate/builders/station-data.js` prints `0`, which it does not before this task. `scripts/gate.sh make check` prints `exit=0` (the em-dash gate included). Testing scope: copy is data; no test asserts it.

### Task 4: A new station says once that the engine will restart, and the steps carry no cost lines

- **Files:** hqptuner/static/store/faceplate/builders/station-data.js, hqptuner/static/store/faceplate/builders/station.js, hqptuner/static/components/faceplate/builders/StationBuilder.js, hqptuner/static/components/faceplate/builders/StationSteps.js, hqptuner/static/components/faceplate/builders/StationChecks.js, hqptuner/static/components/faceplate/builders/StationDevice.js, tests/js/components/faceplate-builders/station-steps.test.js, tests/js/components/faceplate-builders/station-device.test.js, tests/js/components/faceplate-builders/builder.test.js, docs/spec/faceplate.md
- **Reads:** hqptuner/static/store/signals.js, docs/spec/faceplate.md, docs/spec/design-system.md, .claude/skills/copy-rules/SKILL.md
- **Decisions:** D-19
- **Action:** Tests first, run red. Behavior, the owner's ruling of 2026-11-28: when a new station is started while playback is running, the builder says once, up front, `Building a station restarts the engine several times. We recommend stopping playback first.` (owner-approved, verbatim). With no playback running it says nothing. It is a line, not a gate: nothing is disabled, nothing waits, and every action proceeds as before. The per-step cost lines go: the one under Refresh devices and under the USB listings button, the IPv6 step's and the Connection step's. A skipped step prints no line saying it was skipped (the owner rejected both "Skipped:" guide lines): the walk just skips it. `docs/spec/faceplate.md` "Station builder" says the same.
- **Verify:** the touched component test files print `exit=0` through `scripts/gate.sh`, and the new tests fail against Task 3's tree. `scripts/gate.sh make check` prints `exit=0`. Testing scope: the line shown for a new station while playing, absent while not playing and absent for Change something; stop there.

### Task 5: Every Station builder page fits at every plate format

- **Files:** hqptuner/static/css/builder.css, hqptuner/static/components/faceplate/builders/StationRates.js, hqptuner/static/components/faceplate/builders/StationOverview.js
- **Reads:** docs/spec/design-system.md, tests/e2e/fit/test_views_fit_every_format.py, tests/e2e/conftest.py
- **Decisions:** D-17, D-18
- **Action:** The owner saw the DAC bits known values run off the page. The fit test already says so and was never run: with `HQPTUNER_CHROMIUM=/usr/lib64/chromium-browser/headless_shell` exported, `tests/e2e/fit/test_views_fit_every_format.py -k station-builder` fails 7 of 7 at `06242e05`, with `'9:[data-stage="bits"]/-': ['main.page.pbpage x 485px']` (298 to 485 px across formats) and `'1:[data-stage="overview"]/-': ['main.page.pbpage y 76px']` (21 to 76 px at the auto sizes). That run is the red proof; write no new test. Behavior: the DAC bits page shows all four known values whole inside the page at every format, and the Overview shows whole at every format. Fix the layout in the design system's terms; no fit exemption, no skip-list entry, no shortened copy. The e2e suite runs locally against wire fakes and is not a CI-only job.
- **Verify:** `HQPTUNER_CHROMIUM=/usr/lib64/chromium-browser/headless_shell scripts/gate.sh .venv/bin/pytest -m e2e --no-cov -q tests/e2e/fit/test_views_fit_every_format.py` prints `exit=0`. `scripts/gate.sh make check` prints `exit=0`.

### Task 6: Connection comes before USB listings, and coax or Toslink skips USB listings

- **Files:** hqptuner/static/model/builders/station.js, hqptuner/static/store/faceplate/builders/station.js, hqptuner/static/components/faceplate/builders/StationSteps.js, tests/js/model/builders/station.test.js, tests/js/store/faceplate-builders/station.test.js, tests/js/components/faceplate-builders/station-steps.test.js, docs/spec/faceplate.md
- **Reads:** docs/spec/faceplate.md, docs/spec/testing.md
- **Decisions:** D-24, D-22
- **Action:** Tests first, run red. Behavior, the owner's ruling of 2026-11-28: the steps run Name, Backend, Device, IPv6, Connection, USB listings, Rates, DAC bits · Gain, Volume, Hardware, in the rail, on the Overview and for Next and Back. USB listings is skipped when the Connection answer is coax or Toslink, and still skipped unless two listings are included; with no Connection answer the two-listings rule decides alone. A skipped step still says nothing (D-22). `docs/spec/faceplate.md` "Station builder" states the new order and the skip rule. `docs/spec/wizard/wizard.md` is not edited.
- **Verify:** the touched test files print `exit=0` through `scripts/gate.sh`, and the new or changed tests fail against Task 5's tree. `scripts/gate.sh make check` prints `exit=0`.

### Task 7: Connection is answered from the rates the device announced

- **Files:** hqptuner/static/store/faceplate/builders/station.js, hqptuner/static/model/builders/station.js, hqptuner/static/components/faceplate/builders/StationSteps.js, tests/js/model/builders/station.test.js, tests/js/store/faceplate-builders/station.test.js, tests/js/components/faceplate-builders/station-steps.test.js, docs/spec/faceplate.md, .filepawl.toml
- **Reads:** hqptuner/static/store/narrow/devicecaps.js, hqptuner/engine/devicecaps.py, hqptuner/core/readings.py, hqptuner/static/model/builders/station.js#limitsOf
- **Decisions:** D-25, D-14, D-20
- **Action:** Tests first, run red. Behavior, the owner's ruling of 2026-11-28: coax is locked at 4x PCM and Toslink at 2x, so a device that announces a PCM rate above 4x is on USB or I2S. When a station is opened, new or saved, and the announcement the app already holds (`device_caps`, the one the Output drawer reads) names that station's device and carries a PCM rate above 4x, the Connection step comes up answered USB / I2S with its limits set from that announcement, with no tap and no restart. In every other case (no announcement, another device's, nothing above 4x) Connection comes up unanswered as today; coax and Toslink are never inferred. The user's own tap still overrides, and the check still runs on tap. `docs/spec/faceplate.md` says the same.
- **Verify:** the touched test files print `exit=0` through `scripts/gate.sh`, and the new tests fail against Task 6's tree. `scripts/gate.sh make check` prints `exit=0`.

### Task 8: The Volume, IPv6 and Hardware answers come up from what the station and the engine already say

- **Files:** hqptuner/static/store/faceplate/builders/station.js, hqptuner/static/model/builders/station.js, hqptuner/static/components/faceplate/builders/StationSteps.js, hqptuner/static/components/faceplate/builders/StationHardware.js, tests/js/model/builders/station.test.js, tests/js/store/faceplate-builders/station.test.js, tests/js/components/faceplate-builders/station-steps.test.js, tests/js/components/faceplate-builders/station-hardware.test.js, docs/spec/faceplate.md, .filepawl.toml
- **Reads:** hqptuner/static/model/builders/station.js#volumeAnswers, hqptuner/static/model/builders/station.js#hardwareAnswers, docs/spec/faceplate.md
- **Decisions:** D-26, D-13, D-08
- **Action:** Tests first, run red. Behavior, the owner's ruling of 2026-11-28, for a station as it opens, new or saved: the Volume step's adjustable Yes / No line is lit from the station's Fixed volume setting; the IPv6 step's IPv4 / IPv6 line is lit from the station's IPv6 setting; the Hardware step's GPU and E-core questions come up answered from what the engine runs now. Each is the answer the user would have had to give to arrive at the value already shown; a tap changes it as before. Opening a station this way leaves the copy unchanged: nothing reads as edited and Save writes nothing new until the user changes something. The clipped-material question and the two-card questions are not derived.
- **Verify:** the touched test files print `exit=0` through `scripts/gate.sh`, and the new tests fail against Task 7's tree. `scripts/gate.sh make check` prints `exit=0`.

### Task 9: The rail and the Overview read every step's answer

- **Files:** hqptuner/static/store/faceplate/builders/station.js, hqptuner/static/store/faceplate/builders/station-data.js, hqptuner/static/components/faceplate/builders/StationOverview.js, hqptuner/static/components/faceplate/builders/StationBuilder.js, tests/js/store/faceplate-builders/station.test.js, tests/js/components/faceplate-builders/station.test.js, tests/js/components/faceplate-builders/builder.test.js, docs/spec/faceplate.md, .filepawl.toml
- **Reads:** .claude/skills/copy-rules/SKILL.md, hqptuner/static/store/faceplate/builders/station-data.js, docs/spec/faceplate.md
- **Decisions:** D-27, D-19
- **Action:** Load `copy-rules`. Tests first, run red. Behavior, the owner's ruling of 2026-11-28: Connection, Rates, DAC bits · Gain, Volume and Hardware each show the station's value in the rail and on the Overview's holds, where they read empty today; a step with no answer yet reads empty, a skipped step reads `Skipped`. A reading is built from words already approved (an answer's own label, a value with its unit) wherever those exist. Any reading that needs a new word is put to the owner as a short list before it lands, each with where it shows, and returns as a `decision` checkpoint; it lands only as the owner words it. Then the Overview and every step still fit (Task 5's Verify line, run again).
- **Verify:** the touched test files print `exit=0` through `scripts/gate.sh`, and the new tests fail against Task 8's tree. Task 5's fit command prints `exit=0`. `scripts/gate.sh make check` prints `exit=0`.

### Task 10: Picking an answer never restarts the engine

- **Files:** hqptuner/static/components/faceplate/builders/StationSteps.js, hqptuner/static/components/faceplate/builders/StationRates.js, hqptuner/static/components/faceplate/builders/StationHardware.js, hqptuner/static/components/faceplate/builders/StationDevice.js, hqptuner/static/store/faceplate/builders/station.js, hqptuner/static/model/builders/station.js, hqptuner/static/css/builder.css, tests/js/components/faceplate-builders/station-steps.test.js, tests/js/components/faceplate-builders/station-rates.test.js, tests/js/components/faceplate-builders/station-device.test.js, tests/js/components/faceplate-builders/station-hardware.test.js, tests/js/store/faceplate-builders/station.test.js, docs/spec/faceplate.md, .filepawl.toml
- **Reads:** docs/spec/faceplate.md, docs/spec/design-system.md, .claude/skills/copy-rules/SKILL.md, hqptuner/static/store/faceplate/builders/station-data.js
- **Decisions:** D-28, D-25, D-01
- **Action:** Tests first, run red. What happened, 2026-11-28 18:45: the owner picked `USB or I2S/IIS` on the Connection step while music played, and the pick itself sent `POST /api/station/checks/connection`, which restored the daemon's config twice and restarted the engine. Behavior: on every step, picking an answer line only selects it and sends the daemon nothing. A check that restarts or rescans the engine starts only from a button of its own, drawn with the answer it belongs to, and it still starts on that tap whether or not anything is playing (D-01: no gate, nothing disabled). Connection: picking USB / I2S selects; when the held announcement names the station's device its limits are set from it with no check (D-25's rule, now also on a pick); the check runs only from its button, worded with the check word the 48k-family DSD button already carries. IPv6: picking Yes selects and shows the same Start the "I don't know" answer already shows; it no longer runs at once. Go through every answer line, segment, tick and number field on all ten steps and confirm by test that none but a check's own button sends a non-GET request; any other found is fixed here the same way. No new word is written: a button that needs a word not already approved is a `decision` checkpoint, not agent copy. `docs/spec/faceplate.md` "Station builder" says the same.
- **Verify:** the touched test files print `exit=0` through `scripts/gate.sh`, and the new tests fail against Task 9's tree. Task 5's fit command prints `exit=0`. `scripts/gate.sh make check` prints `exit=0`.

### Task 11: The Rates step draws the output rate dial at a readable size

- **Files:** hqptuner/static/components/faceplate/builders/StationRates.js, hqptuner/static/css/builder.css, tests/js/components/faceplate-builders/station-rates.test.js
- **Reads:** docs/spec/design-system.md, hqptuner/static/components/faceplate/drawers/output.js, hqptuner/static/css/drawer.css
- **Decisions:** D-18
- **Action:** The owner called the Rates step's output rate setting comically small. Measured at `425f20d4` (the same at `06242e05`): the dial sits in the 330 px control column (`builder.css:161`, `tokens.css:227`), so its 806-unit drawing is scaled to 0.407 and its tier text is 8 px tall and its frequency text 5 px tall at every format. The Output drawer draws the same dial across the full row (`drawer.css:54` `.drow-full`), 853 to 1086 px wide, tier text 23 to 29 px. Behavior: the Rates step draws the dial across the full width of its row, as the Output drawer does, so its text is no smaller than the builder's own body text at any format; the step's other rows keep their layout and the page still fits. Lowest lane that observes it; if only the browser does, the fit run plus a measured width in the report is the proof and no e2e test is added for it.
- **Verify:** the touched test file prints `exit=0` through `scripts/gate.sh`. Task 5's fit command prints `exit=0`. The report gives the dial's measured width and tier text height on the Rates step at 1133x744, 1180x820 and 1366x1024. `scripts/gate.sh make check` prints `exit=0`.

### Task 12: The Device step carries the owner's two paragraphs of 2026-11-30

- **Files:** hqptuner/static/store/faceplate/builders/station-data.js
- **Reads:** .claude/skills/copy-rules/SKILL.md, hqptuner/static/store/faceplate/builders/station-data.js
- **Decisions:** D-19
- **Action:** Load `copy-rules`. The owner reworded the Device step's two paragraphs on 2026-11-30; land them character for character in place of the two `deviceMore` paragraphs. First: `If you see multiple ambiguous listings and can't tell which is correct, e.g., if you have two Holo Reds but can't tell which you need right now, power the other(s) down and click Refresh devices so that only the one you want is left.` Second: `If there is only one physical device but you see multiple listings, select both and we'll disambiguate them in a minute. This is common for setups with a separate DDC or streamer which connects to the DAC over USB.` `docs/spec/wizard/wizard.md` is not edited.
- **Verify:** `scripts/gate.sh make check` prints `exit=0` (the em-dash gate included). Testing scope: copy is data; no test asserts it.

### Task 13: Each Backend answer reads on one line, its backends named beneath

- **Files:** hqptuner/static/components/faceplate/builders/StationSteps.js, hqptuner/static/store/faceplate/builders/station-data.js, hqptuner/static/css/builder.css, tests/js/components/faceplate-builders/station-steps.test.js, docs/spec/faceplate.md, .filepawl.toml
- **Reads:** docs/spec/design-system.md, docs/spec/faceplate.md, hqptuner/static/css/drawer.css, .claude/skills/copy-rules/SKILL.md
- **Decisions:** D-17, D-19
- **Action:** Tests first, run red. The owner asked on 2026-11-30 why the Backend step's two answers wrap. Cause: an answer's label sits in the 330 px control column (`builder.css:167`, `tokens.css:227`) and the column beside it is empty. Behavior, in the owner's words of that day: each answer reads whole on one line at every plate format, with the backends it stands for on a line of their own beneath it. `My HQPlayer device outputs directly to my DAC or DDC` over `ALSA, CoreAudio, WASAPI/ASIO`; `HQPlayer streams to this endpoint over my home network` over `Network Audio Adapter (NAA)`. The parenthesized backend leaves each answer's own line, since the line beneath now carries it. The answers keep their order and what each one writes. Fix the layout in the design system's terms; an answer line on any other step that wraps the same way for the same cause is fixed here too. `docs/spec/faceplate.md` "Station builder" says the same.
- **Verify:** the touched test file prints `exit=0` through `scripts/gate.sh`, and the new tests fail against Task 12's tree. Task 5's fit command prints `exit=0`. The report gives each Backend answer's measured line count at 1133x744, 1180x820 and 1366x1024. `scripts/gate.sh make check` prints `exit=0`.

### Task 14: The IPv6 step explains detection only under I don't know, and prints no manual paragraph

- **Files:** hqptuner/static/components/faceplate/builders/StationSteps.js, tests/js/components/faceplate-builders/station-steps.test.js, docs/spec/faceplate.md
- **Reads:** docs/spec/wizard/wizard.md, docs/spec/faceplate.md
- **Decisions:** D-28, D-19
- **Action:** Tests first, run red. What the owner saw, 2026-11-30: the IPv6 step prints `Enable/disable IPv6 support. Enabled by default.` beside its answers, and prints `HQPTuner will detect whether your LAN can use IPv6 for NAA discovery...` whichever of Yes and I don't know is picked. Behavior: the wizard's detection explanation, its skip hint and Skip show only under I don't know, as `docs/spec/wizard/wizard.md` §1.4 places them. Yes shows Start alone; the check still runs only from that button (Task 10's rule holds) and prints the wizard's Yes lines as it runs. No shows none of them. The IPv6 step shows no manual paragraph for the setting. No new word is written. `docs/spec/faceplate.md` "Station builder" says the same.
- **Verify:** the touched test file prints `exit=0` through `scripts/gate.sh`, and the new or changed tests fail against Task 13's tree. `scripts/gate.sh make check` prints `exit=0`.

### Task 15: The NAA bring-up has a way back, and the Backend step has a way in

- **Files:** hqptuner/static/components/faceplate/builders/StationSteps.js, hqptuner/static/components/faceplate/builders/StationDevice.js, hqptuner/static/store/faceplate/builders/station.js, hqptuner/static/css/builder.css, tests/js/components/faceplate-builders/station-steps.test.js, tests/js/components/faceplate-builders/station-device.test.js, tests/js/store/faceplate-builders/station.test.js, docs/spec/faceplate.md, .filepawl.toml
- **Reads:** docs/spec/faceplate.md, docs/spec/design-system.md, docs/spec/wizard/wizard.md, .claude/skills/copy-rules/SKILL.md
- **Decisions:** D-17, D-01
- **Action:** Tests first, run red. What the owner saw, 2026-11-30: the Name step's `here` opens the NAA bring-up and nothing returns to the Name step short of closing the builder; and the Backend step, where NAA is chosen, has no way to the bring-up at all. Today `here` jumps to the Device step with the bring-up open, and Back there goes to Backend by step order. Behavior: the bring-up, however it was opened, shows a way back that returns the user to the step and state they opened it from. Opened from the Backend step it returns to the Backend step; once Task 17 moves the device line, no way in remains on the Name step; opened on the Device step it returns to the Device step's listings. The Backend step carries a way in to the bring-up. Nothing typed or picked before opening it is lost. Use words already approved (`Network Audio Adapters ›`, `Back`); a word not already approved is a `decision` checkpoint, not agent copy. `docs/spec/faceplate.md` "Station builder" says the same.
- **Verify:** the touched test files print `exit=0` through `scripts/gate.sh`, and the new tests fail against Task 14's tree. Task 5's fit command prints `exit=0`. `scripts/gate.sh make check` prints `exit=0`.

### Task 16: Each Connection answer names its limits beneath it

- **Files:** hqptuner/static/components/faceplate/builders/StationSteps.js, hqptuner/static/store/faceplate/builders/station-data.js, hqptuner/static/css/builder.css, tests/js/components/faceplate-builders/station-steps.test.js, docs/spec/faceplate.md, .filepawl.toml
- **Reads:** docs/spec/design-system.md, docs/spec/faceplate.md, .claude/skills/copy-rules/SKILL.md
- **Decisions:** D-17, D-19
- **Action:** Tests first, run red. Behavior, the owner's words of 2026-11-30: each Connection answer carries a line beneath it, drawn as Task 13 draws the Backend step's. `USB or I2S/IIS` over `Up to 32x PCM or DSD2048, pending device limitations.`; `S/PDIF coaxial` over `Up to 4x PCM or DSD64 via DoP.`; `S/PDIF Toslink` over `Up to 2x PCM.` (the owner's line, its closing period added to match the other two). The answers keep their order, what each one sets, and the `Check` button under USB / I2S. Where the rail and the Overview read a Connection answer they read its own line, not the line beneath. `docs/spec/faceplate.md` "Station builder" says the same.
- **Verify:** the touched test file prints `exit=0` through `scripts/gate.sh`, and the new tests fail against Task 15's tree. Task 5's fit command prints `exit=0`. `scripts/gate.sh make check` prints `exit=0`.

### Task 17: The Overview greets with what the Station Builder is for, and the wizard's two paragraphs move to their steps

- **Files:** hqptuner/static/store/faceplate/builders/station-data.js, hqptuner/static/components/faceplate/builders/StationOverview.js, hqptuner/static/components/faceplate/builders/StationSteps.js, hqptuner/static/components/faceplate/builders/StationDevice.js, hqptuner/static/css/builder.css, tests/js/components/faceplate-builders/station.test.js, tests/js/components/faceplate-builders/station-steps.test.js, tests/js/components/faceplate-builders/station-device.test.js, docs/spec/faceplate.md, .filepawl.toml
- **Reads:** .claude/skills/copy-rules/SKILL.md, docs/spec/faceplate.md, docs/spec/design-system.md
- **Decisions:** D-19, D-17
- **Action:** Load `copy-rules`. Tests first, run red. The owner opened the builder and met `We'll start by...`, which belongs where those things are decided. Behavior: the Overview opens with the owner's greeting below, character for character, as three paragraphs, where the wizard's intro sits today. The wizard paragraph beginning `We'll start by defining your stations` shows on the Name step. The wizard paragraph beginning `While you can set up any number of endpoints/stations` shows on the Device step. Neither wizard paragraph shows on the Overview, and neither is reworded. The Name step holds only naming (D-36): the device line (`If the device isn't plugged in...`) moves to the Device step, where its `here` opens the bring-up in place; the `HQPTuner Tips` line leaves the Name step, and where it goes is a `decision` checkpoint put to the owner (proposed: the Overview, beside Matrix profiles), so until the owner says, it shows nowhere and the task stays open. The greeting: `The Station Builder offers a guided approach to building a station (or "profile" in HQPlayer's official parlance). This is a collection of settings that tell HQPlayer how to get the music to your DDC, streamer, or DAC: the device it's streaming to, how it streams that music, and in what format. People who only have one working HQPlayer-capable setup don't need to fuss with this; people who need to switch between, e.g., living room and den setups, or separate speaker and headphone rigs, should set up a station for each.` Then: `Unlike sound-shaping settings, many of these options have "correct" answers. The Station Builder helps you figure out those answers and stores them for use again later.` Then: `None of these choices are binding: everything can be re-configured later.` `docs/spec/faceplate.md` "Station builder" says the same.
- **Verify:** the touched test files print `exit=0` through `scripts/gate.sh`, and the new tests fail against Task 16's tree. Task 5's fit command prints `exit=0`. `scripts/gate.sh make check` prints `exit=0`. Testing scope: which paragraphs show on the Overview, the Name step and the Device step; copy is data and no test asserts its words.

### Task 18: The builders are titled Station Builder and Profile Builder

- **Files:** hqptuner/static/store/faceplate/builders/station-data.js, hqptuner/static/store/faceplate/builders/profile-data.js, hqptuner/static/components/faceplate/Header.js, docs/spec/faceplate.md
- **Reads:** .claude/skills/copy-rules/SKILL.md
- **Decisions:** D-19
- **Action:** Load `copy-rules`. The owner's greeting writes `Station Builder` and the owner asked for the titles to match it. Behavior: every place the user reads either builder's name (page title, close label, menu entry, any line of copy) reads `Station Builder` or `Profile Builder`. Code comments and docstrings are not user-facing and are left alone. `docs/spec/faceplate.md` names them the same way where it quotes what the user reads.
- **Verify:** `scripts/gate.sh make check` prints `exit=0`. The report lists every user-facing string changed, with its file and line. Testing scope: copy is data; no test asserts it.

### Task 19: The device line's closing period stays with its link

- **Files:** hqptuner/static/components/faceplate/builders/StationDevice.js, hqptuner/static/css/builder.css, tests/js/components/faceplate-builders/station-steps.test.js
- **Reads:** docs/spec/design-system.md, hqptuner/static/css/primitives.css
- **Decisions:** D-18
- **Action:** The owner saw the Name step's final period wrap onto a line by itself; Task 17 has since moved that line to the Device step, so measure it there. The period is its own text run after the `here` button (`StationDevice.js` `run`, `.seemore` at `primitives.css:102`). Measure it first in the browser at 1133x744, 1180x820 and 1366x1024 and report which mark wraps and where; if it is not this period, report what it is before changing anything. Behavior: a closing mark that follows a link in builder copy stays on the line with the link at every plate format. The wording does not change. Lowest lane that observes it; if only the browser does, the measured before and after in the report is the proof and no e2e test is added for it.
- **Verify:** the report gives the measured line of the period before and after at the three sizes. Task 5's fit command prints `exit=0`. `scripts/gate.sh make check` prints `exit=0`.

### Task 20: The 48kHz-family DSD answer is read from the rates already known, with no button of its own

- **Files:** hqptuner/static/components/faceplate/builders/StationRates.js, hqptuner/static/store/faceplate/builders/station-checks.js, hqptuner/static/store/faceplate/builders/station.js, hqptuner/static/model/builders/station.js, hqptuner/static/store/faceplate/builders/station-data.js, hqptuner/static/lib/api.js, hqptuner/api/routes/stations.py, hqptuner/core/checks/limitchecks.py, tests/js/components/faceplate-builders/station-rates.test.js, tests/js/components/faceplate-builders/station.test.js, tests/js/store/faceplate-builders/station-checks.test.js, tests/js/store/faceplate-builders/station.test.js, tests/js/model/builders/station.test.js, tests/api/errors/test_station_check_routes.py, tests/core/test_dsd48_check.py, docs/spec/faceplate.md, docs/spec/api.md, docs/spec/openapi.json, .filepawl.toml
- **Reads:** hqptuner/engine/devicecaps.py, hqptuner/static/store/narrow/devicecaps.js, hqptuner/core/checks/limitchecks.py, docs/spec/faceplate.md, docs/spec/testing.md
- **Decisions:** D-28, D-25
- **Action:** Tests first, run red. The owner asked why 48kHz DSD has a check of its own. It has no reason to: the answer is whether any DSD rate the device announced is a whole multiple of 48 kHz times 64 (`limitchecks.py` `dsd48_verdict`), and the button only reruns the Connection check's two restarts to read the same rate list again. Behavior: the Rates step has no `Check 48kHz DSD` button. Whenever the builder holds the announced rates for the station's device (the held announcement that names it, or the Connection check's result), the DSD rates setting comes up set from them: the 48 kHz family included when one is announced, 44.1 kHz only when none is. With no announcement for the device the setting is left as the station holds it and the user sets it by hand as today. No restart is made for it, and the user's own pick on the setting still wins. The four checks that remain keep their buttons. Anything left with no caller is deleted, on the client and the server. `docs/spec/faceplate.md` "Station builder" says the same.
- **Verify:** the touched test files print `exit=0` through `scripts/gate.sh`, and the new or changed tests fail against Task 19's tree. Task 5's fit command prints `exit=0`. `scripts/gate.sh make check` prints `exit=0`.

### Task 21: Volume says what its answer means, and its headroom answer comes up from the station

- **Files:** hqptuner/static/store/faceplate/builders/station.js, hqptuner/static/model/builders/station.js, hqptuner/static/store/faceplate/builders/station-data.js, hqptuner/static/components/faceplate/builders/StationSteps.js, tests/js/model/builders/station.test.js, tests/js/store/faceplate-builders/station.test.js, tests/js/components/faceplate-builders/station-steps.test.js, tests/js/components/faceplate-builders/station.test.js, docs/spec/faceplate.md, .filepawl.toml
- **Reads:** hqptuner/static/model/builders/station.js#volumeAnswers, .claude/skills/copy-rules/SKILL.md, docs/spec/faceplate.md
- **Decisions:** D-26, D-27, D-19
- **Action:** Load `copy-rules`. Tests first, run red. What the owner saw: the rail reads `Volume` then `No`, which says no to nothing; and a station already fixed at -3 dB still asks the clipped-material question as if unanswered. Behavior, one: in the rail and on the Overview's holds, Volume reads `Adjustable` when the answer is Yes and `Fixed, ` followed by the station's fixed level with its unit when the answer is No (`Fixed, −3 dB`); both wordings are the owner's, approved as written. Behavior, two: a station that holds a fixed volume level opens with the clipped-material question already answered by that level, the answer that would have arrived at it, so nothing asks the user for it; a tap changes it as before and nothing reads as edited until the user changes something. The two-card questions stay underived. `docs/spec/faceplate.md` "Station builder" says the same.
- **Verify:** the touched test files print `exit=0` through `scripts/gate.sh`, and the new tests fail against Task 20's tree. Task 5's fit command prints `exit=0`. `scripts/gate.sh make check` prints `exit=0`.

### Task 22: The owner builds, changes, renames and deletes a station at the hand-back URL

- **Files:** hqptuner/static/store/faceplate/builders/station-data.js
- **Reads:** .claude/skills/hand-back/SKILL.md, .claude/skills/live-daemon/SKILL.md, .claude/task-check.sh
- **Decisions:** D-01, D-11, D-10, D-07
- **Action:** Load `hand-back`. Run `bash .claude/task-check.sh` and give the owner the hand-back URL it prints. Read every screenshot you take with your own eyes, element by element, before handing back. Ask the owner, in their own browser against the live daemon, to: build a New station through all ten steps and save it; change a station that is not loaded and save (no restart); save the loaded station (the cost shown, then the restart); rename a station; delete a station that is not loaded; tap each of the five checks, with music playing if they choose, and see the daemon back on its config after each. Do not tap anything against the live daemon yourself. A defect the owner reports goes back to the plan task it belongs to; this task edits `station-data.js` only if the owner changes approved copy while looking, and then only to land their words verbatim.
- **Verify:** human-verify: `.claude/task-check.sh` prints its health check passing and the hand-back URL; the owner says, in their own words, that the build, change, rename, delete and the five checks behaved as the Station builder spec says (AC7). Testing scope: the owner's eyes and the live daemon; no automated test.

## Notes

- Plan 8 holds the copy approval and the hand-back because both need every earlier plan in place; it carries no test-pin edits, since each earlier plan's pin edits landed with the behavior that changed them (a commit may not carry a failing gate).
