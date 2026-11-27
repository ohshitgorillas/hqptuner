---
phase: 12
plan: 6
depends_on: [3, 5]
requirements:
  - STAT-01
files:
  - hqptuner/static/model/builders/station.js
  - tests/js/model/builders/station.test.js
  - hqptuner/static/store/faceplate/builders/station-data.js
  - hqptuner/static/store/faceplate/builders/station.js
  - tests/js/store/faceplate-builders/station.test.js
  - hqptuner/static/components/faceplate/builders/StationBuilder.js
  - hqptuner/static/components/faceplate/builders/StationSteps.js
  - tests/js/components/faceplate-builders/station-steps.test.js
  - hqptuner/static/lib/api.js
  - hqptuner/static/store/faceplate/builders/station-checks.js
  - tests/js/store/faceplate-builders/station-checks.test.js
  - hqptuner/static/components/faceplate/builders/StationDevice.js
  - tests/js/components/faceplate-builders/station-device.test.js
  - hqptuner/static/css/builder.css
---

# Phase 12: Station builder - Plan 6: The walk, Name, Backend and Device

## Goal

A user can build a station from scratch in the Station builder, change one, and delete one, as `docs/spec/faceplate.md` "Station builder" describes it. This plan puts the ten steps on the rail, gives every step its page frame, and builds the first three steps with the NAA bring-up and Refresh devices, so a station can be named, given a backend and a device, and saved.

## Must be true when done

- The rail lists Overview then Name, Backend, Device, IPv6, USB listings, Connection, Rates, DAC bits · Gain, Volume and Hardware, each reading its answer or `Skipped`; a tap opens any of them in any order.
- IPv6 reads `Skipped` unless the backend is NAA; USB listings reads `Skipped` unless two listings are included.
- Each step page shows the wizard's question as its guide line, Back and Next, and Review on the last step, which returns to the Overview.
- Name, Backend and Device write into the builder's copy only; nothing is staged in the drawers' pending buffer.
- The Device step lists the daemon's listings in a glass well grouped by host, an include box each; Refresh devices states its cost and then rescans; the NAA bring-up opens in place from `Network Audio Adapters ›`, from the Name step's `here`, and on its own when an NAA backend lists nothing.
- A New station's copy starts on IPv4.

## Context

- Locked: D-06 (own copy), D-13 (a new station starts on IPv4), D-16 (no hash outcome read), D-17 (the Profile builder's grammar on `model/builders/builder.js`), D-18 (each step borrows the owning drawer's control and paragraph), D-19 (wizard copy verbatim with `preset` as `station`; agent lines marked DRAFT), D-01 (a check is never refused).
- Spec: `docs/spec/faceplate.md` "Station builder"; copy source `docs/spec/wizard/wizard.md` §1 to §1.7 and §4. Patterns: `ProfileBuilder.js` `ProfileRail`, `ProfileSteps.js` (`choiceLine`, `choiceRow`, the step page), `drawer/Field.js` `field`, `store/prose.js` `describe` for a setting's paragraph, `drawers/output/DevicePicker.js` and `store/faceplate/drawers/output.js` `deviceView` for the listings and their grouping.
- Borrowing a drawer's control here means the control and its paragraph bound to the builder's copy (a `value` and `set` over the copy, as `field` takes them), never to `effective` and `edit`, which are the pending buffer's.
- Out of scope: IPv6 to Hardware steps (Plan 7), the Overview's intro, holds and chain picture (Plan 8), owner approval of copy (Plan 8), any `CHANGELOG.md` entry.
- Every gate goes through `scripts/gate.sh`; `make check` pins most of the 18 cores for a few minutes; the e2e fit run starts chromium for about a minute.

## Tasks

### Task 1: The walk's decisions

- **Files:** hqptuner/static/model/builders/station.js, tests/js/model/builders/station.test.js
- **Reads:** hqptuner/static/model/builders/builder.js#nextStep, hqptuner/static/model/builders/builder.js#prevStep, hqptuner/static/model/builders/profile.js, tests/js/model/builders/profile.test.js, docs/spec/faceplate.md
- **Decisions:** D-17
- **Action:** Tests first, run red. DOM-free decisions, each returning its value: the ten step ids in the spec's order; whether a step is skipped given the copy (IPv6 unless the backend is the network backend; USB listings unless exactly two listings are included; no other step skips); Next and Back through `builder.js` `nextStep` and `prevStep` over that skip rule. The skip reason texts are copy (Task 2), not decided here.
- **Verify:** `scripts/gate.sh node --import ./tests/js/support/vendor-resolve.js --test tests/js/model/builders/station.test.js` prints `exit=0`, and the file fails at the base. Testing scope: the skip rule for each backend and for zero, one and two listings; Next from Device over a skipped IPv6 and USB landing on Connection; stop there.

### Task 2: The builder's copy is the wizard's, verbatim

- **Files:** hqptuner/static/store/faceplate/builders/station-data.js
- **Reads:** docs/spec/wizard/wizard.md, docs/spec/faceplate.md, hqptuner/static/store/faceplate/builders/profile-data.js, .claude/skills/copy-rules/SKILL.md
- **Decisions:** D-19, D-02
- **Action:** Load `copy-rules` first. Into `station-data.js`, beside Plan 1's and Plan 3's strings, put the wizard's screen copy for every step, character for character with `preset` (and `presets`) renamed `station` (`stations`): the intro, the Name question and its HQPTuner Tips and device line, §1.1's question and two answers, §1.2's whole bring-up text (three flavors with the Signalyst link, the tip, the Refresh devices paragraph, CRITICAL: READ THIS with both firewall commands and the fallback line), §1.3, §1.4's question, answers and every running and verdict line, §1.5, §1.6's question, answers, running line, the "Here's what your hardware supports" block, the DAC bits paragraph and known values and the gain paragraph, §1.7's questions, answers and both hints, §4's intro, tip, questions and answers. Fix "possbile" silently (copy-rules: mechanical slips). Narration between the quotes is not copy. The §1.5 lines saying the remaining listing is kept contradict D-02; write corrected lines as agent copy. Every agent-written line (step titles that are not the wizard's, skip reasons, cost lines for Refresh devices and each check, the corrected USB lines, any button text beyond the wizard's) carries a `// DRAFT` comment on its line. No em dashes anywhere (gated).
- **Verify:** `scripts/gate.sh make lint-js` prints `exit=0`; `grep -c "possbile" hqptuner/static/store/faceplate/builders/station-data.js` prints `0`; `grep -c "Network Audio Adapters (NAAs) come in three flavors" hqptuner/static/store/faceplate/builders/station-data.js` prints `1`, which it does not at the base; `grep -n "preset" hqptuner/static/store/faceplate/builders/station-data.js` finds no wizard line still saying preset. Testing scope: copy is data (`docs/spec/testing.md` rule 9); no test asserts it.

### Task 3: The store holds every answer in the builder's copy

- **Files:** hqptuner/static/store/faceplate/builders/station.js, tests/js/store/faceplate-builders/station.test.js
- **Reads:** hqptuner/static/store/faceplate/builders/station.js, hqptuner/static/model/builders/station.js, hqptuner/static/store/schema/options.js#DISCOVERY, hqptuner/static/store/faceplate/builders/profile.js#answerOf
- **Decisions:** D-06, D-13
- **Action:** Tests first, run red. Behavior: the store writes a setting's answer into the builder's copy and reads it back; it holds the step answers that are not settings (the backend question's pick, the listings included, later the connection, volume and hardware answers); each rail entry's reading is the step's answer as the copy holds it, or `Skipped` while the walk's skip rule (Task 1) skips it (the Profile builder rail's reading; the reason is the step page's to say); a New station's copy starts with `net_ipv6` on IPv4 whatever the running config holds (D-13; take the value from the Discovery options, not a literal). Nothing writes the drawers' pending buffer.
- **Verify:** `scripts/gate.sh node --import ./tests/js/support/vendor-resolve.js --test tests/js/store/faceplate-builders/station.test.js` prints `exit=0`, and the new tests fail against Plan 3's store. Testing scope: an answer written then read, a rail reading per answered step, IPv6 reading `Skipped` under ALSA, New on IPv4 with the running config on IPv6, the pending buffer untouched; stop there.

### Task 4: The rail lists the ten steps and each step has its page

- **Files:** hqptuner/static/components/faceplate/builders/StationBuilder.js, hqptuner/static/components/faceplate/builders/StationSteps.js, tests/js/components/faceplate-builders/station-steps.test.js
- **Reads:** hqptuner/static/components/faceplate/builders/StationBuilder.js, hqptuner/static/components/faceplate/builders/ProfileBuilder.js#ProfileRail, hqptuner/static/components/faceplate/builders/ProfileSteps.js, docs/spec/design-system.md
- **Decisions:** D-17
- **Action:** Component tests first, run red. Behavior: the rail shows Overview then the ten steps, each with its title and its reading from Task 3 (skipped entries in the Profile builder's skip style); a tap on any entry opens that page, in any order; a step page has the title row with its close button, the step count, the wizard's question as the guide line (or the skip reason for a skipped step), the step's rows, then Back and Next, Next reading Review on the last step and returning to the Overview. Rows for steps that Plan 6 and Plan 7 build come from one table keyed by step id, as `ProfileSteps.js` `ROWS` does; a step this plan does not build yet shows its guide line and no rows. Rail entries keep `data-stage`; step pages carry `data-step` (the fit test's identities).
- **Verify:** `scripts/gate.sh node --import ./tests/js/support/vendor-resolve.js --test tests/js/components/faceplate-builders/station-steps.test.js` prints `exit=0`, and the file fails at the base. `scripts/gate.sh .venv/bin/pytest -m e2e tests/e2e/fit/test_views_fit_every_format.py` prints `exit=0`. Testing scope: eleven rail entries, a tap opening the matching page, Back and Next landing as Task 1 decides, Review returning to the Overview; stop there.

### Task 5: The Name and Backend steps

- **Files:** hqptuner/static/components/faceplate/builders/StationSteps.js, tests/js/components/faceplate-builders/station-steps.test.js
- **Reads:** hqptuner/static/components/faceplate/builders/ProfileSteps.js#choiceRow, hqptuner/static/components/faceplate/builders/ProfileOverview.js#nameWindow, hqptuner/static/components/faceplate/drawers/output.js#OUTPUT_DRAWER, hqptuner/static/store/prose.js#describe
- **Decisions:** D-18, D-19, D-06
- **Action:** Component tests first, run red. Behavior: the Name step holds the name window over the builder's copy, the wizard's tips and its device line, whose `here` opens the NAA bring-up in place (Task 8 builds it; here the link sets what opens). The Backend step shows the wizard's two answers as choice lines beside the manual's paragraph for `backend` (`describe`), and a tap writes the network or ALSA backend into the copy. Values come from the backend select's own options, never a literal.
- **Verify:** `scripts/gate.sh node --import ./tests/js/support/vendor-resolve.js --test tests/js/components/faceplate-builders/station-steps.test.js` prints `exit=0`, and the new tests fail against Task 4's tree. Testing scope: typing reaching the copy's name, `here` setting the bring-up open, each backend line writing its backend into the copy and lighting; stop there.

### Task 6: The builder runs a check when tapped and prints its lines

- **Files:** hqptuner/static/lib/api.js, hqptuner/static/store/faceplate/builders/station-checks.js, tests/js/store/faceplate-builders/station-checks.test.js
- **Reads:** hqptuner/api/routes/stations.py, hqptuner/static/lib/api.js#api, hqptuner/static/store/faceplate/drawers/output.js#rescanDevices, hqptuner/static/store/faceplate/builders/station.js
- **Decisions:** D-01, D-11, D-16
- **Action:** Tests first, run red. Behavior: the client gets one method per check route Plans 4 and 5 serve. A store runs one check at a tap, whatever is playing, and never refuses or holds it (D-01); while it runs, its state names the running lines the wizard prints in order, then its verdict when the answer lands, with the server's readback beside it; a failed call ends in a failure state that says why. It reads no URL hash (D-16). It writes nothing into the copy itself; each step decides what a verdict writes (Plan 7).
- **Verify:** `scripts/gate.sh node --import ./tests/js/support/vendor-resolve.js --test tests/js/store/faceplate-builders/station-checks.test.js` prints `exit=0`, and the file fails at the base. Testing scope: a tap calling the route once, running then verdict states, a failure state on a refused call, the copy untouched by the store; stop there.

### Task 7: The Device step lists the listings and rescans

- **Files:** hqptuner/static/components/faceplate/builders/StationDevice.js, hqptuner/static/components/faceplate/builders/StationSteps.js, hqptuner/static/css/builder.css, tests/js/components/faceplate-builders/station-device.test.js
- **Reads:** hqptuner/static/components/faceplate/drawers/output/DevicePicker.js, hqptuner/static/store/faceplate/drawers/output.js#deviceView, hqptuner/static/store/faceplate/drawer.js#rowOptions, docs/spec/design-system.md
- **Decisions:** D-18, D-06, D-15
- **Action:** Component tests first, run red. Behavior: the Device step shows the station backend's listings in a glass well grouped by host, the way `deviceView` groups them, an include box each; including one listing writes it as the station's device in the copy; including two marks the USB listings step as applying (Task 1) and leaves the device to that step; Refresh devices carries its cost line and runs the bring-up check from Task 6, the well showing the listings the answer carries. Nothing records a hidden listing (D-15). Read `docs/spec/design-system.md` before the CSS for the well.
- **Verify:** `scripts/gate.sh node --import ./tests/js/support/vendor-resolve.js --test tests/js/components/faceplate-builders/station-device.test.js` prints `exit=0`, and the file fails at the base. `scripts/gate.sh .venv/bin/pytest -m e2e tests/e2e/fit/test_views_fit_every_format.py` prints `exit=0`. Testing scope: groups by host, one include writing the device, two includes un-skipping USB listings, Refresh devices calling the check and the well taking its listings; stop there.

### Task 8: The NAA bring-up opens in place

- **Files:** hqptuner/static/components/faceplate/builders/StationDevice.js, hqptuner/static/store/faceplate/builders/station.js, tests/js/components/faceplate-builders/station-device.test.js
- **Reads:** hqptuner/static/components/faceplate/builders/StationDevice.js, docs/spec/wizard/wizard.md, docs/spec/faceplate.md
- **Decisions:** D-19, D-01
- **Action:** Component tests first, run red. Behavior: the bring-up's text (Task 2, the wizard's §1.2 in full, its link a real link, its commands as code) opens in place on the Device step from `Network Audio Adapters ›`, from the Name step's `here` (Task 5), and on its own when the backend is NAA and the listing is empty; its Refresh devices is the same check as the Device step's; it closes when its trigger is tapped again. Nothing is refused or held while something plays.
- **Verify:** `scripts/gate.sh node --import ./tests/js/support/vendor-resolve.js --test tests/js/components/faceplate-builders/station-device.test.js` prints `exit=0`, and the new tests fail against Task 7's tree. `scripts/gate.sh make check` prints `exit=0`. Testing scope: open from each of the three triggers, closed with a non-empty NAA listing and no trigger, Refresh devices inside it calling the check; stop there.
