---
phase: 12
plan: 15
depends_on: [9, 10, 11, 12, 13, 14]
requirements:
  - STAT-01
  - STAT-02
files:
  - docs/spec/faceplate.md
  - hqptuner/static/store/faceplate/builders/station-data.js
  - hqptuner/data/settings.json
  - hqptuner/static/store/faceplate/bottom/switcher.js
---

# Phase 12: Station builder - Plan 15: The spec, the owner's approval of every new line, and the hand-back

## Goal

A user can build a station from scratch in the Station builder, change one, and delete one, as `docs/spec/faceplate.md` "Station builder" describes it. This plan brings the spec in line with what Plans 9 to 14 built, lands the owner's wording for every line still marked DRAFT, and puts the whole builder in front of the owner against the live daemon.

## Must be true when done

- `docs/spec/faceplate.md` "Station builder" describes the nine-step walk, the disambiguation page, IPv6 on Device, Connection settling DSD, Output mode with Auto, one rate per mode, the 48 kHz DSD answer from known rates, the Backend answers and the WASAPI/ASIO question, the NAA way back, the greeting and the readings.
- No builder line is marked DRAFT, and every line the owner approved reads character for character on the page decided for it.
- At the hand-back URL the owner builds, changes, renames and deletes a station against the live daemon and says, in their own words, that it behaved as the spec says.

## Context

- Locked: D-42 (the spec rewritten as planned changes of behavior: the step list, the USB listings rule, the check list, IPv6, the clipped-material line), D-41 (no line ships marked DRAFT), D-01, D-29, D-16, D-13, D-23.
- The owner's approval is the gate for Task 2: agent copy is a proposal until signed off, character for character (`copy-rules`). Utility strings (button text, units, option names) need no sign-off; prose, titles, captions, hints, readings and questions do.
- Out of scope: any `CHANGELOG.md` entry (the v2 changelog is the owner's alone); `docs/spec/wizard/wizard.md`; reviewers (owner-commissioned only); the mock viewer's hash line (D-22).
- `.claude/task-check.sh` runs `make check`, rebuilds `hqptuner:dev` and health-checks `:8090`; it pins most of the 18 cores for several minutes. Say so before it runs.

## Tasks

### Task 1: The faceplate spec's Station Builder section says what the builder now does

- **Files:** docs/spec/faceplate.md
- **Reads:** docs/spec/faceplate.md, .planning/phases/12/CONTEXT.md
- **Decisions:** D-42, D-07, D-08, D-09, D-10, D-12, D-19, D-27, D-28, D-30, D-33, D-35, D-36
- **Action:** Rewrite the "Station Builder" section so each bullet states the behavior Plans 9 to 14 built and nothing else: the steps (Name, Backend, Device, Connection, Output mode, Rates, DAC bits · Gain, Volume, Hardware); the Device step's IPv6 row for an NAA station (Yes shows Start with its own lines; the detection text, hint and Skip only under I don't know); the disambiguation page after Device with two listings included, no rail entry, no Overview row, no step number, gone once run or a listing unticked, at most two listings included; the four checks on their own buttons (Refresh devices, Start, Disambiguate, Check); Connection settling DSD with the DoP and any-DSD rows; Output mode with PCM, SDM and Auto; Rates asking one rate, both on Auto; the 48 kHz DSD answer read from known DSD rates with no button; Backend's two answers, the local backend the form lists and the WASAPI/ASIO question; the NAA bring-up's way back and Backend's link; the Overview's greeting and Tips; the clipped-material question lit from the Auto level (replacing "not derived"); the Volume and Output mode readings. The 48k-family check and the IPv6 and USB listings steps leave the section. Markdown through `Edit`, soft-wrapped.
- **Verify:** `grep -c "Name, Backend, Device, Connection, Output mode, Rates, DAC bits · Gain, Volume, Hardware" docs/spec/faceplate.md` prints `1`, and `grep -c "Check 48kHz DSD\|The clipped-material question and the two-card questions are not derived\|Name, Backend, Device, IPv6" docs/spec/faceplate.md` prints `0` (they print `0` and a count above 0 before). `.venv/bin/python .claude/hooks/md-softwrap.py --check docs/spec/faceplate.md` exits 0. Testing scope: a doc edit; no test.

### Task 2: The owner words every line still marked DRAFT, and none ships marked

- **Files:** hqptuner/static/store/faceplate/builders/station-data.js, hqptuner/data/settings.json, hqptuner/static/store/faceplate/bottom/switcher.js, docs/spec/faceplate.md
- **Reads:** .claude/skills/copy-rules/SKILL.md, hqptuner/static/store/faceplate/builders/station-data.js, hqptuner/data/settings.json, .planning/CAPTURE.md
- **Decisions:** D-41, D-28, D-33, D-35, D-36, D-39, D-40
- **Action:** Load `copy-rules`. Put before the owner one short list, each line with where it shows: every builder line marked `// DRAFT` (the Output mode guide line, the Backend answers' first lines, the WASAPI/ASIO question, the −6 dB and Manual Volume readings, and any other a Plan 9 to 14 task marked); the Backend guide line, whose approved wording (`ALSA (advanced Linux sound architecture) or NAA`) no longer matches a step naming CoreAudio, WASAPI and ASIO, flagged as a factual error asking for the owner's wording; the CoreAudio backend description and device tooltip Plan 10 put in `settings.json`; and, as flags on owner copy that shipped as written, "in the HQPlayer's" in the greeting, "AES/EBU" dropped from the coax label, no final period on the Toslink line, "wizard" in the Combo paragraph, and "Snapshot Builder" though the owner named only Station and Profile. Return it as a `decision` checkpoint. Land the owner's wording character for character, then remove every DRAFT mark. A line the owner rejects without new wording stays out of the build and the task stays open; nothing ships marked.
- **Verify:** human-verify: the owner's answer on each listed line, in their own words, is quoted in the task's commit body. `grep -rn "DRAFT" hqptuner/static/store/faceplate/builders hqptuner/static/components/faceplate/builders` prints nothing (it prints the marks Plans 11 to 13 wrote before). `scripts/gate.sh make check` prints `exit=0` (the em-dash gate included). Testing scope: copy is data; no test asserts it.

### Task 3: The owner builds, changes, renames and deletes a station at the hand-back URL

- **Files:** hqptuner/static/store/faceplate/builders/station-data.js
- **Reads:** .claude/skills/hand-back/SKILL.md, .claude/skills/live-daemon/SKILL.md, .claude/task-check.sh
- **Decisions:** D-01, D-29, D-16, D-13, D-23, D-07, D-30
- **Action:** Load `hand-back`. Run `bash .claude/task-check.sh` and give the owner the hand-back URL it prints. Read every screenshot you take with your own eyes, element by element. Do not tap anything against the live daemon yourself. Ask the owner, in their own browser against the live daemon, to: build a New station through the nine steps and save it; change a station that is not loaded and save (no restart); save the loaded station (the cost shown, then the restart); rename a station; delete a station that is not loaded; tap Refresh devices, IPv6 Start, Disambiguate and the Connection Check, with music playing if they choose, and see the daemon back on its config after each; see the 48 kHz DSD answer appear with no button; pick Auto in the builder's Output mode step, the Output drawer and the Setting Switcher. Put to the owner the open questions this phase left: whether the NAA bring-up should stop taking the Device page's well over; the at-most-two-listings rule; coax writing DoP on; whether Output mode should steer away from SDM and Auto when Connection settled that the DAC takes no DSD. A defect the owner reports goes back to the plan task it belongs to; this task edits `station-data.js` only if the owner changes approved copy while looking, and then only to land their words verbatim.
- **Verify:** human-verify: `.claude/task-check.sh` prints its health check passing and the hand-back URL; the owner says, in their own words, that the build, change, rename, delete and the four checks behaved as the Station Builder spec says (AC7), and answers each open question. Testing scope: the owner's eyes and the live daemon; no automated test.

## Notes

- This plan holds the spec rewrite, the copy approval and the hand-back because each needs every earlier plan in place; it carries no test-pin edits, since each earlier plan's landed with the behavior that changed it (a commit may not carry a failing gate).
- PLAN-8 Task 12 (the earlier hand-back) never ran against the 2026-11-30 decisions; Task 3 here replaces it.
