---
phase: 12
plan: 7
depends_on: [6]
requirements:
  - STAT-01
files:
  - hqptuner/static/store/faceplate/drawers/output.js
  - hqptuner/static/components/faceplate/drawers/output/RateDial.js
  - tests/js/components/faceplate-drawers-output/drawers-output-dial-source.test.js
  - hqptuner/static/components/faceplate/builders/StationSteps.js
  - hqptuner/static/components/faceplate/builders/StationChecks.js
  - tests/js/components/faceplate-builders/station-steps.test.js
  - hqptuner/static/model/builders/station.js
  - tests/js/model/builders/station.test.js
  - hqptuner/static/store/faceplate/builders/station.js
  - tests/js/store/faceplate-builders/station.test.js
  - hqptuner/static/components/faceplate/builders/StationRates.js
  - tests/js/components/faceplate-builders/station-rates.test.js
  - hqptuner/static/components/faceplate/builders/StationHardware.js
  - tests/js/components/faceplate-builders/station-hardware.test.js
  - hqptuner/static/css/builder.css
  - .filepawl.toml
  - hqptuner/static/store/faceplate/builders/station-checks.js
  - tests/js/store/faceplate-builders/station-checks.test.js
---

# Phase 12: Station builder - Plan 7: IPv6 to Hardware

## Goal

A user can build a station from scratch in the Station builder, change one, and delete one, as `docs/spec/faceplate.md` "Station builder" describes it. This plan builds the last seven steps, so every answer the wizard asks for reaches the builder's copy and Save.

## Must be true when done

- IPv6 (NAA only), USB listings (two listings only) and the 48k-family DSD check print the wizard's lines as they run, then its verdict, and the verdict lands in the station's answers: IPv6 on only when the NAA stayed listed, the listing that went as the station's device, and the 48k family in or out of the station's DSD rates as the 48k-family check answered.
- Connection: USB or I2S runs the check and its answer sets the rate limits; coax and Toslink fix the limits themselves, and the dial hatches everything beyond them.
- Rates shows the rate dial, DSD support and DSD rates bound to the station's answers, never to the drawers' staged edits.
- DAC bits · Gain offers the manual's known values one tap each; PCM gain compensation grays without native DSD.
- Volume: Yes sets fixed volume Off, range -60 to -3 dB and startup -40 dB; No sets fixed volume Auto at the clipped-material answer's headroom, with both hints, the second behind `… see more`.
- Hardware's result reads in Settings' terms, and Save writes it to every station.

## Context

- Locked: D-01, D-02, D-06, D-08, D-11, D-13, D-14, D-18 (each step borrows the owning drawer's control and paragraph: Discovery, rate dial, DSD support, DSD rates, DAC bits, PCM gain compensation), D-19.
- Builds on Plan 6's step table (`StationSteps.js`), store answers (`store/.../station.js`), walk decisions (`model/builders/station.js`) and check runner (`station-checks.js`), and on Plan 3's save, which takes the answers and the Hardware overrides.
- The rate dial today reads only the pending buffer (`store/faceplate/drawers/output.js` `dialView`, `pickTier`, `dragTier`, `keyTier` over `effective` and `edit`). Borrowing it (Task 1) gives it a source: the drawer keeps its own, unchanged; the builder passes one over its copy. Caller-side delta: zero existing call sites change their behavior (the one call site, `components/faceplate/drawers/output.js` `RateRow`, keeps the drawer source by default), and one new call site is added in `StationRates.js`.
- Two GPUs, settled by the owner (2026-11-27): the user chooses which card takes convolution and which takes resampling; the builder does not decide it from which card is more powerful. The owner's guidance for that choice, verbatim: "depends on complexity of convolution and desired resampling filters". The manual leaves it open too: §4.7 Advanced, page 38, says only "Same or different GPU can be selected separately for performing filters and other DSP tasks, and convolution and other large operations", and `hqplayerd-readme.txt:87-93` defines `cuda_dev` as the default device and `cuda_cdev` as the convolution device. The line the step shows for this guidance is copy: the owner's words are the source, marked `// DRAFT` until Plan 8's approval lands the final wording.
- Out of scope: the Overview's intro, holds and chain picture and copy approval (Plan 8); any `CHANGELOG.md` entry; any probe of filter design.
- Every gate goes through `scripts/gate.sh`; `make check` pins most of the 18 cores for a few minutes; the e2e fit run starts chromium for about a minute.

## Tasks

### Task 1: The rate dial takes a source

- **Files:** hqptuner/static/store/faceplate/drawers/output.js, hqptuner/static/components/faceplate/drawers/output/RateDial.js, tests/js/components/faceplate-drawers-output/drawers-output-dial-source.test.js
- **Reads:** hqptuner/static/store/faceplate/drawers/output.js#dialView, hqptuner/static/store/faceplate/drawers/output.js#pickTier, hqptuner/static/store/faceplate/drawers/output.js#dragTier, hqptuner/static/store/faceplate/drawers/output.js#keyTier, hqptuner/static/components/faceplate/drawers/output/RateDial.js#RateDial, tests/js/components/faceplate-drawers-output/drawers-output.test.js, tests/js/components/faceplate-drawers-output/drawers-output-pin.test.js, tests/js/support/rendered/outputdrawer.js
- **Decisions:** D-18
- **Pins:** tests/js/components/faceplate-drawers-output/drawers-output.test.js, tests/js/components/faceplate-drawers-output/drawers-output-pin.test.js, tests/js/components/faceplate-drawers-output/drawers-output-pin-glass.test.js
- **Action:** Tests first, run red. Behavior: `RateDial` can be given a source other than the drawer's: the two band limits read from it, a tier pick, drag or arrow key writes to it, the hatch comes from limits it supplies, and under it there is no pin picker, no playing lamp and no restart mark; with no source given, the dial is exactly today's drawer dial. Every existing dial test stays green unchanged (they pin the drawer's behavior). Keep the tier arithmetic in one place: the source supplies values and writers, `output.js` still builds the tiers.
- **Verify:** `scripts/gate.sh node --import ./tests/js/support/vendor-resolve.js --test tests/js/components/faceplate-drawers-output/drawers-output-dial-source.test.js` prints `exit=0`, and the file fails at the base; `scripts/gate.sh npm test` prints `exit=0` with the three pinned drawer dial files unchanged. Testing scope: a sourced dial reading and writing its source and not the pending buffer, its hatch from the source's limits, no picker; the drawer dial is pinned already; stop there.

### Task 2: The IPv6 step runs its check and keeps IPv6 only on a pass

- **Files:** hqptuner/static/components/faceplate/builders/StationSteps.js, hqptuner/static/components/faceplate/builders/StationChecks.js, tests/js/components/faceplate-builders/station-steps.test.js
- **Reads:** hqptuner/static/store/faceplate/builders/station-checks.js, hqptuner/static/components/faceplate/drawers/output.js#OUTPUT_DRAWER, docs/spec/wizard/wizard.md
- **Decisions:** D-13, D-01, D-11, D-18, D-19
- **Action:** Component tests first, run red. Behavior: the IPv6 step offers the wizard's three answers as choice lines beside the manual's Discovery paragraph; Yes runs the IPv6 check at once with the wizard's "Enabling IPv6..." line, I don't know shows the wizard's explanation with Start and Skip, No keeps IPv4. A shared check-lines component (`StationChecks.js`, used again by Tasks 3, 4 and 5) prints a check's running lines then its verdict and its cost line. On the kept verdict the copy's Discovery becomes IPv6; on any other it stays IPv4. Never refused while something plays.
- **Verify:** `scripts/gate.sh node --import ./tests/js/support/vendor-resolve.js --test tests/js/components/faceplate-builders/station-steps.test.js` prints `exit=0`, and the new tests fail against Plan 6's tree. Testing scope: each answer's effect, the kept and not-kept verdicts' writes to the copy, the running lines shown before the verdict; stop there.

### Task 3: The USB listings step writes the listing that went

- **Files:** hqptuner/static/components/faceplate/builders/StationSteps.js, tests/js/components/faceplate-builders/station-steps.test.js
- **Reads:** hqptuner/static/components/faceplate/builders/StationChecks.js, hqptuner/core/checks/usbcheck.py, docs/spec/faceplate.md
- **Decisions:** D-02, D-15, D-01
- **Action:** Component tests first, run red. Behavior: with two listings included, the step shows the instruction to unplug the DAC and the check's button; a tap runs the USB listings check with the two listings; on the device verdict the copy's device becomes the listing that went (D-02) and the step reads that device; on either failure verdict the step prints the failure line naming which (both gone, neither gone) and the device stays unset. Nothing records a hidden listing (D-15).
- **Verify:** `scripts/gate.sh node --import ./tests/js/support/vendor-resolve.js --test tests/js/components/faceplate-builders/station-steps.test.js` prints `exit=0`, and the new tests fail against Task 2's tree. Testing scope: the device verdict writing the listing that went, each failure verdict leaving the device unset; stop there.

### Task 4: The Connection step runs the check or fixes the limits

- **Files:** hqptuner/static/model/builders/station.js, tests/js/model/builders/station.test.js, hqptuner/static/components/faceplate/builders/StationSteps.js, tests/js/components/faceplate-builders/station-steps.test.js
- **Reads:** hqptuner/static/model/builders/station.js, hqptuner/static/store/faceplate/drawers/output.js#dialView, hqptuner/core/checks/limitchecks.py, docs/spec/wizard/wizard.md
- **Decisions:** D-14, D-18, D-01
- **Action:** Tests first, run red. In the model, the limits each answer fixes, as a value: coax (AES/EBU or S/PDIF) 4x PCM and DSD64 via DoP; Toslink 2x PCM and no DSD; and, for USB or I2S, the limits the Connection check's answer announces (an "announced nothing" answer fixes nothing, so the dial stays whole). Rates are read from the dial's tiers, never written as literals. The step offers the wizard's three answers as choice lines; USB or I2S runs the Connection check through the check-lines component; every answer writes the limits it fixes into the copy, which Task 5's dial hatches beyond.
- **Verify:** `scripts/gate.sh node --import ./tests/js/support/vendor-resolve.js --test tests/js/model/builders/station.test.js tests/js/components/faceplate-builders/station-steps.test.js` prints `exit=0`, and the new tests fail against Task 3's tree. Testing scope: the model's limits for each answer and for an announced and an unannounced check answer; the step running the check only for USB or I2S; stop there.

### Task 5: The Rates step borrows the dial and runs the 48k-family check

- **Files:** hqptuner/static/components/faceplate/builders/StationRates.js, hqptuner/static/components/faceplate/builders/StationSteps.js, hqptuner/static/store/faceplate/builders/station.js, tests/js/components/faceplate-builders/station-rates.test.js
- **Reads:** hqptuner/static/components/faceplate/drawers/output/RateDial.js#RateDial, hqptuner/static/components/faceplate/drawers/output.js#OUTPUT_DRAWER, hqptuner/static/store/prose.js#describe, docs/spec/wizard/wizard.md
- **Decisions:** D-18, D-14, D-06
- **Action:** Component tests first, run red. Behavior: the Rates step shows the rate dial (Task 1) with the builder's copy as its source and the Connection limits as its hatch, then the station backend's DSD support and DSD rates rows with their paragraphs, bound to the copy; the 48k-family DSD check runs on its button through the check-lines component and prints the wizard's "Here's what your hardware supports" block from the answers, its verdict as the block's 48kHz DSD line; a no takes the 48k family out of the copy's DSD rates and a yes puts it in (values from the DSD rates options, never a literal), an "announced nothing" answer writes nothing, and the limits stay the user's to change afterwards, as the wizard's next line asks. Nothing reaches the pending buffer.
- **Verify:** `scripts/gate.sh node --import ./tests/js/support/vendor-resolve.js --test tests/js/components/faceplate-builders/station-rates.test.js` prints `exit=0`, and the file fails at the base. Testing scope: a dial pick writing the copy and not the buffer, the hatch from fixed limits, the check's block printed after its verdict, a no and a yes verdict each writing the copy's DSD rates and an unannounced one writing nothing; stop there.

### Task 6: The DAC bits · Gain step

- **Files:** hqptuner/static/components/faceplate/builders/StationSteps.js, tests/js/components/faceplate-builders/station-steps.test.js
- **Reads:** hqptuner/static/components/faceplate/drawers/output.js#formatRows, hqptuner/static/store/prose.js#describe, docs/spec/wizard/wizard.md
- **Decisions:** D-18
- **Action:** Component tests first, run red. Behavior: the step offers the manual's known DAC bits values from the wizard's list, one tap each writing that value into the copy's backend DAC bits field, beside the borrowed DAC bits control and its paragraph; the PCM gain compensation control and paragraph follow, grayed (with its gray line) while the copy holds no native DSD, as the wizard says it applies only when native DSD is possible.
- **Verify:** `scripts/gate.sh node --import ./tests/js/support/vendor-resolve.js --test tests/js/components/faceplate-builders/station-steps.test.js` prints `exit=0`, and the new tests fail against Task 5's tree. Testing scope: a known value's tap writing the copy, gain grayed without native DSD and live with it; stop there.

### Task 7: The Volume step writes its settings

- **Files:** hqptuner/static/model/builders/station.js, tests/js/model/builders/station.test.js, hqptuner/static/components/faceplate/builders/StationSteps.js, tests/js/components/faceplate-builders/station-steps.test.js
- **Reads:** hqptuner/static/store/faceplate/drawers/volume.js, hqptuner/conf/fixedvol.py, hqptuner/static/components/faceplate/SeeMore.js, docs/spec/wizard/wizard.md, docs/spec/faceplate.md
- **Decisions:** D-18, D-19
- **Action:** Tests first, run red. In the model, the settings each answer writes, as a value: Yes is fixed volume Off, minimum -60 dB, maximum -3 dB, startup -40 dB; No with heavily clipped material is fixed volume Auto at -6 dB headroom, without it Auto at -3 dB. Take the field names and Auto's wire form from the Volume drawer store and `conf/fixedvol.py`. The step offers the wizard's question with its warning, then on No the clipped-material question, Hint 1 in place and Hint 2 behind `… see more` (`SeeMore.js`); each answer writes the model's settings into the copy.
- **Verify:** `scripts/gate.sh node --import ./tests/js/support/vendor-resolve.js --test tests/js/model/builders/station.test.js tests/js/components/faceplate-builders/station-steps.test.js` prints `exit=0`, and the new tests fail against Task 6's tree. Testing scope: the model's three settings sets, the step writing them, Hint 2 folded; stop there.

### Task 8: The Hardware step resolves to Settings' terms

- **Files:** hqptuner/static/model/builders/station.js, tests/js/model/builders/station.test.js, hqptuner/static/components/faceplate/builders/StationHardware.js, hqptuner/static/components/faceplate/builders/StationSteps.js, tests/js/components/faceplate-builders/station-hardware.test.js
- **Reads:** docs/spec/wizard/wizard.md, hqptuner/fields/register.py, hqptuner/static/components/faceplate/settings/hardware.js, hqptuner/static/components/faceplate/settings/HardwareBlocks.js, hqptuner/static/store/faceplate/settings/hardware.js, docs/spec/faceplate.md
- **Decisions:** D-08, D-19
- **Action:** Tests first, run red. Before writing, settle from the manual with the hqpdoc tools what each `ecores` value and `cuda` value means, For two GPUs the user picks which entered card takes convolution (`cuda_cdev`) and which takes resampling (`cuda_dev`), beside the owner's guidance line (Context); the model never assigns the cards itself. In the model, wizard §4's table as a value: each hardware answer to the `cuda`, `multicore`, `ecores`, `cuda_dev` and `cuda_cdev` overrides (2+ GPUs with indices: convolution on one card, resampling on the other; one GPU by its rating; no GPU by E-cores). The step asks the wizard's questions (the GPU indices only for two GPUs), shows the result in the labels Settings' Hardware acceleration uses, and puts the overrides in the copy's Hardware answers, which Plan 3's save writes to every station with one restart. The step says it is the machine's, not the station's.
- **Verify:** `scripts/gate.sh node --import ./tests/js/support/vendor-resolve.js --test tests/js/model/builders/station.test.js tests/js/components/faceplate-builders/station-hardware.test.js` prints `exit=0`, and the new tests fail against Task 7's tree. `scripts/gate.sh .venv/bin/pytest -m e2e tests/e2e/fit/test_views_fit_every_format.py` prints `exit=0`. `scripts/gate.sh make check` prints `exit=0`. Testing scope: the model's overrides for each row of the table (parametrized), the step writing them and showing Settings' labels; stop there.
