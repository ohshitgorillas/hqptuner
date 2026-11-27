# Phase 12: Station builder - Context

Gathered: 2026-11-27

Feeds: /cad-plan 12

## Scope boundary

In: the Station builder in the header's existing `station` body, as `docs/spec/faceplate.md` "Station builder" describes it: the Overview, the rail and the ten steps (Name, Backend, Device, IPv6, USB listings, Connection, Rates, DAC bits · Gain, Volume, Hardware); building a New station, changing one, renaming one and deleting one; the five checks against the daemon (NAA bring-up with Refresh devices, IPv6, USB listings, Connection, 48k-family DSD) as new backend operations; the served delete route; the Hardware answers written to every station; the builder's copy, owner-approved; `docs/spec/state.md`, `docs/spec/api.md` and `docs/spec/openapi.json` amended where save, delete and rename change.

Out: any idle gate, refusal or disabled control on a builder action; a store of hidden USB listings; a shipped default config; the mock viewer's hash outcomes (`#naa-none`, `#ipv6-fail`, `#usb-fail-gone`, `#usb-fail-none`, `#dsd48-no`) as app behavior; the Profile builder and the Snapshot builder; any `CHANGELOG.md` entry; any measurement of HQPlayer's filter design.

Deferred: None

Plan shape: multiple plans (owner: big, planning splits the work into several plans inside this phase).

## Durable decisions

- D-01 (checks run when tapped): each builder check runs when the user taps it, whether or not something is playing, with its cost stated on its line, and is never refused or held for idle. The idle gate binds dev and test runs against the production daemon only. Refusing a check while music plays, and a builder that never touches the daemon, were the alternatives. ROADMAP.md criterion 3 ("only when it is idle") and `docs/internal/v2-roadmap.md:78` are superseded by this decision; STAT-01 was reworded to match (owner approval 2026-11-27). Evidence: owner answer 2026-11-27; `CLAUDE.md` "User actions always proceed"; `hqptuner/core/engineread.py:112-124` ("No idle gate: interrupting playback is the user's call to spend"); `hqptuner/api/deps.py:8-12`.
- D-02 (USB listings verdict): of two listings of one device, the listing that disappears after the DAC is unplugged and the devices are rescanned is the station's device; the surviving listing is the one not wanted. Both gone, or neither gone, is the failure verdict. `docs/spec/wizard/wizard.md:116-118` says the opposite ("finds the remaining device listing", "The surviving device is locked in"); the owner wrote it down wrong. Evidence: owner correction 2026-11-27; `docs/spec/wizard/wizard.md:108-122`; `docs/spec/faceplate.md:286-287`.
- D-03 (delete takes everything): deleting a station removes its store file, the daemon's mirror, its snapshots, its matrix profile membership, its description, its listening mode and its auto-pilot record, so a station saved later under the same name starts empty. Keeping the other records hidden was the alternative. Evidence: owner answer 2026-11-27; `docs/spec/state.md:19,31`; `hqptuner/presets/store/presets.py:250-266` (today removes the file and the active pointer only); `hqptuner/presets/store/live.py:341`; `hqptuner/presets/presetops.py:246`.
- D-04 (rename carries everything): changing the Name of a saved station moves the station and every record D-03 lists to the new name, and nothing stays under the old one. A name fixed once saved was the alternative. The store has no rename today. Evidence: owner answer 2026-11-27; `hqptuner/presets/store/presets.py`; `hqptuner/static/model/builders/builder.js:184-200`.
- D-05 (New station base): a New station is a copy of the running config with the steps' answers written over it. The loaded station's saved file, and a default config shipped with HQPTuner, were the alternatives. Evidence: owner answer 2026-11-27; `docs/spec/state.md:18` ("snapshot the running config into the store"); `hqptuner/conf/engineconf.py:253`.
- D-06 (answers in the builder's copy): the builder's answers live in its own copy and are never staged in the shared pending buffer the drawers and the Profile builder use. Staging the loaded station's answers in the pending buffer was the alternative. Evidence: owner confirmation 2026-11-27; `docs/spec/faceplate.md:276` ("Edits a copy"); `hqptuner/static/store/faceplate/builders/profile.js:144-162`.

## Decisions

- D-07 (what a save costs): saving a station that is not loaded writes the store only, with no restore and no restart; it is that station's saved file with the answers written in. Saving the loaded station, or new Hardware answers, says what the restart costs and then restarts. Evidence: owner confirmation 2026-11-27; `docs/spec/state.md:18` ("a save never restores"); `docs/spec/faceplate.md:276`; `hqptuner/presets/presetlane.py:203-226` (today's save captures the running config only); `hqptuner/conf/presetconf.py:141`.
- D-08 (Hardware in every station): the Hardware answers are written into every station in HQPTuner's own store. Evidence: owner confirmation 2026-11-27; `docs/spec/faceplate.md:291`; `docs/spec/wizard/wizard.md` §4; `hqptuner/core/applyops.py:199-219` (today edits the daemon's archive members, not the store).
- D-09 (delete route): `DELETE /api/preset/{name}`, removed in f9d0b088, is served again. The case in `tests/api/errors/test_unserved_routes_gone.py` that pins its absence changes with the plan as a planned change of behavior. Evidence: owner confirmation 2026-11-27; `hqptuner/api/routes/config.py:167`; `hqptuner/presets/store/presets.py:250`; `docs/spec/openapi.json:4522`.
- D-10 (no Delete on the loaded station): Delete is not shown for the loaded station. Evidence: owner confirmation 2026-11-27; `docs/spec/faceplate.md:283`; `hqptuner/static/components/faceplate/builders/ProfileOverview.js:287`.
- D-11 (a check restores): a check puts back what it changed on the running daemon and confirms by readback. Evidence: owner confirmation 2026-11-27; `docs/spec/faceplate.md:276`; `docs/spec/wizard/wizard.md:90`; `.claude/skills/live-daemon/SKILL.md`.
- D-12 (the checks are new): NAA bring-up, IPv6, USB listings, Connection and 48k-family DSD are new backend operations on the tested HTTP lane; none exists today. Evidence: owner confirmation 2026-11-27; `hqptuner/core/engineread.py:112-124`; `docs/spec/protocol.md:62`; `hqptuner/fields/register.py:217`.
- D-13 (IPv6): a new station starts on IPv4. The check restarts the daemon with IPv6 on and keeps IPv6 only if the NAA stays listed. Evidence: owner confirmation 2026-11-27; `docs/spec/faceplate.md:287`; `docs/spec/wizard/wizard.md:86-106`.
- D-14 (device limits): the Connection and 48k-family DSD checks read the limits hqplayerd logs when it connects to the device, the only source of them. Evidence: owner confirmation 2026-11-27; `hqptuner/engine/devicecaps.py:1-13`.
- D-15 (no hidden listings): no store of hidden USB listings is built; the faceplate spec does not carry the wizard's "hidden from future lists". Evidence: owner confirmation 2026-11-27; `docs/spec/faceplate.md:286`; `docs/spec/wizard/wizard.md:118`.
- D-16 (mock hashes): the hash outcomes belong to the mock viewer; the app reads none of them. Evidence: owner confirmation 2026-11-27; `docs/spec/faceplate.md:292-294`.
- D-17 (shell): the builder fills the existing `station` body in the Profile builder's grammar, on the shared builder model. Evidence: owner confirmation 2026-11-27; `hqptuner/static/app.js:73-87`; `hqptuner/static/components/faceplate/Header.js:218-219`; `hqptuner/static/store/faceplate/view.js:9`; `hqptuner/static/model/builders/builder.js:1-220`; `hqptuner/static/components/faceplate/builders/ProfileBuilder.js`.
- D-18 (borrowed controls): each step borrows the owning drawer's control and paragraph. Evidence: owner confirmation 2026-11-27; `docs/spec/faceplate.md:285`; `hqptuner/static/components/faceplate/drawers/output.js:72,150`; `hqptuner/static/components/faceplate/builders/ProfileSteps.js:200`.
- D-19 (copy): the copy is the wizard's, verbatim, with `preset` as `station`; every agent line stays marked DRAFT until the owner approves it, and none ships marked. Evidence: owner confirmation 2026-11-27; `docs/spec/faceplate.md:277`; `CLAUDE.md` "User-facing text is owner-approved, verbatim".

## Acceptance criteria

- [ ] AC1: The header's Station builder opens the Overview. From the rail, each of the ten steps (Name, Backend, Device, IPv6, USB listings, Connection, Rates, DAC bits · Gain, Volume, Hardware) opens in any order, and each rail entry shows its answer or `Skipped`. (ci: check)
- [ ] AC2: A New station saved from the builder appears in the station picker and loads with the answers given; every setting no step asks about equals the config that was running at the save. (ci: check)
- [ ] AC3: Saving a station that is not loaded sends the daemon no restore and no restart. Saving the loaded station, or changed Hardware answers, shows the restart cost and then restarts, and the Hardware answers are in every stored station afterwards. (ci: check)
- [ ] AC4: Refresh devices, the IPv6 check, the USB listings check, the Connection check and the 48k-family DSD check each start on tap with something playing and with nothing playing, and none is refused. After an IPv6 check that fails, the running config reads IPv4 again. (ci: check)
- [ ] AC5: USB listings: of two listings, when one is gone after the rescan, the one that went is kept as the station's device. Both gone, or neither gone, gives the failure verdict. (ci: check)
- [ ] AC6: Delete is absent for the loaded station. Deleting another removes it from the picker and leaves no snapshot, profile membership, description, listening mode or auto-pilot record under its name. Renaming a saved station leaves all of those under the new name and none under the old. (ci: check)
- [ ] AC7: No builder line is marked DRAFT, and at the hand-back URL the owner builds, changes, renames and deletes a station against the live daemon. (human-verify: needs owner's eyes and the live daemon)

## Flagged assumptions

- The wizard's USB lines at `docs/spec/wizard/wizard.md:116-118` state the reverse of D-02, so their corrected wording is new copy for the owner to approve before it ships - Confident; if wrong: the builder prints a line that contradicts what it does.
- `docs/spec/wizard/wizard.md:146` reads "possbile", fixed silently as a mechanical slip under the standing copy rule; line 127's em dash sits in narration, not screen copy - Likely; if wrong: the em dash gate fails, or a line is reworded without approval.
- ROADMAP.md criterion 3 and `docs/internal/v2-roadmap.md:78` still say the checks run only when the daemon is idle; this workflow edits neither, and D-01 and AC4 govern - Confident; if wrong: `/cad-verify` reads criterion 3 literally.
- hqplayerd logs a device's limits "on every endpoint connect" (`hqptuner/engine/devicecaps.py:5-9`), and 400 log lines read on 2026-11-27 held none; how the check brings about a connect to a device that is not the loaded one is the planner's call - Unclear; if wrong: the Connection and 48k-family checks have nothing to read.
- HQPlayer's docs do not say whether a device rescan alone rediscovers NAAs over IPv6 (`hqplayerd-readme.txt:397-401` gives only "Enable/disable IPv6 support"); the wizard's line says the check restarts the daemon, and D-13 follows it - Likely; if wrong: the check costs a restart a rescan would have spared.
- `docs/spec/state.md:18` says a save snapshots the running config; D-07's save of a station that is not loaded builds from that station's saved file instead, so the spec sentence changes with the plan - Likely; if wrong: `docs/spec/state.md` contradicts the builder.
- `docs/spec/state.md:19,31` names the listening mode and the snapshots as going with a deleted station; profile membership, description and the auto-pilot record are added by D-03, and each store's delete and rename path is untraced - Unclear; if wrong: a record is left behind under the old name.
- Whether a second client or a stale page can still ask the server to delete the loaded station, and what the server answers, is the planner's call under D-10 - Unclear; if wrong: the active pointer clears while the engine still runs that station (`hqptuner/presets/store/presets.py:250-266`).
- STAT-02 says "delete a preset" where the UI name is station - Confident; if wrong: nothing, the wire name stays `preset`.
