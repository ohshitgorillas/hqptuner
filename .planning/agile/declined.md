# Declined: findings this repository said no to

Written by `issue-filing.mjs file` when a gate's finding is DECLINED, read by
`issue-filing.mjs unfixed` as the set it must never ask about again. Same row
grammar as FILED.md: the date, the provider, the repository slug, the finding's
(file, claim) fingerprint and its title.

NOT part of the recall corpus and not a queue. `planning.mjs recall` reads
CAPTURE.md, ARCHIVE.md, the task records and FILED.md by explicit path, and
this file is deliberately absent from that list - a decline is a closed
question, and putting closed questions in front of a planner is the
accumulation the corpus rules exist to prevent. Query it, do not load it.

A line that is not a row is skipped, so a human note added here changes nothing
the seam reads.

- 2026-11-07 github ohshitgorillas/hqptuner 6f85a49fb2065eae: [cadence 6f85a49fb2065eae] Task 2 says to keep `.planning/config.json`'s working-tree content as it is and commit it with full pre-commit. After the merge, the `prettier` hook (integrate `.pre-commit-
- 2026-11-07 github ohshitgorillas/hqptuner 4eb77839e1091b6b: [cadence 4eb77839e1091b6b] The plans only disclose the footprint of the four full `make check` runs (Plan 1 Tasks 1 and 3, Plan 2 Task 4, Plan 3 Task 3). Each runs `test-js` at node's default concurre
- 2026-11-07 github ohshitgorillas/hqptuner cbd6a7df0f651db3: [cadence cbd6a7df0f651db3] The merge puts 168 changed `hqptuner/` files and the rebuilt frontend onto `v2`. The repo rules require `/task-check`, a hand-back URL and the owner's eyes on every visual c
- 2026-11-18 github ohshitgorillas/hqptuner 0339a0101d5eaa42: [cadence 0339a0101d5eaa42] Plan 14 Task 5 builds on `tests/js/support/connpanel.js`, 'which Plan 13 created'. That file does not exist at HEAD, and Plan 14 declares no `depends_on`. Plans 12, 13 and 1
- 2026-11-18 github ohshitgorillas/hqptuner 54c2443d43c8dd65: [cadence 54c2443d43c8dd65] Task 1 sets `threshold` to the combined all-format percentage, then stops if `make jscpd` disagrees. That collision is certain, not conditional, so the task always ends in i
- 2026-11-20 github ohshitgorillas/hqptuner c0e068df00b617bc: [cadence c0e068df00b617bc] The Import EQ popover goes through `parkPanel` too (Import.js:36 passes `park` from parts.js, which calls `parkPanel(panel, HOW)`), but none of the SITES predicates matches
- 2026-11-26 github ohshitgorillas/hqptuner 3841b7dda62adf22: [cadence 3841b7dda62adf22] The new contract contradicts itself about the refresh window. Any File refresh makes every setting with form-sourced limits drop out of `fields` and appear in `unread` as `s
- 2026-11-27 github ohshitgorillas/hqptuner 0c181565293d3641: [cadence 0c181565293d3641] The delete takes no lock against a concurrent apply, load or restore. Every restore archive is built from a /backup taken before the push and copies every other data/cfgs me
- 2026-11-27 github ohshitgorillas/hqptuner b3eedbc80c7b92e5: [cadence b3eedbc80c7b92e5] deletable() treats home() as the loaded station. When no station is loaded, home() falls back to the first saved station (homeOf: stations.find(st => st.active)?.name ?? sta
- 2026-11-28 github ohshitgorillas/hqptuner 943a0bdb6d0433ab: [cadence 943a0bdb6d0433ab] `loaded` is true only when `source` is the active station, so a New-station save (source None) under the loaded station's name overwrites the loaded station's store file as
- 2026-11-28 github ohshitgorillas/hqptuner b6cd48fae4d0ec1d: [cadence b6cd48fae4d0ec1d] stateNow derives `restarts` and `live` from `picked === home()`, but home() falls back to the first station when none is active (builder.js homeOf: `?? stations[0].name`). T
- 2026-11-28 github ohshitgorillas/hqptuner 027e690ecb9f092f: [cadence 027e690ecb9f092f] pick now gates reading a saved station on Promise.all with api.engine(). GET /api/engine takes a fresh daemon backup, while GET /api/preset/{name} for a saved station is doc
- 2026-11-28 github ohshitgorillas/hqptuner 106d546c51653c2c: [cadence 106d546c51653c2c] After a save that renamed the source, a failed re-read or a server error raised after the rename leaves `picked` on the old name, which no longer exists. The next Save then
- 2026-11-28 github ohshitgorillas/hqptuner 4084284388435c10: [cadence 4084284388435c10] Each check computes its answer from `mgr.readings.config_form` without confirming that the form was re-read after the restart or rescan. `refresh_http_forms()`'s outcome and
- 2026-11-28 github ohshitgorillas/hqptuner 454ffe1c748cd18e: [cadence 454ffe1c748cd18e] The wire spec says these routes refuse only with `invalid_input` and `daemon_read_failed`, but the code can return other codes through the registered HQPTunerError handler.
- 2026-11-28 github ohshitgorillas/hqptuner ce0691ffc5adee86: [cadence ce0691ffc5adee86] On the network backend, listings() prefers the last Refresh devices answer over the daemon's served net_device list for as long as that answer is held. clearChecks() is neve
- 2026-12-03 github ohshitgorillas/hqptuner 0d850f7a33b8a054: [cadence 0d850f7a33b8a054] dsdAt48k returns any finished Connection check's answer without checking that it was run for the copy's current station, backend or device. The plan's source is 'the Connect
- 2026-12-03 github ohshitgorillas/hqptuner 077a2f3debb3ad9e: [cadence 077a2f3debb3ad9e] dsdAt48k ignores the Connection answer. Under coax or Toslink it still reads the 48 kHz DSD answer from the held device announcement. Locked decision D-10 says Toslink carri
- 2026-12-03 github ohshitgorillas/hqptuner f0e365e9acc962f4: [cadence f0e365e9acc962f4] The binding faceplate spec still describes the removed contract. It lists the 48k-family DSD check and a 'Check 48kHz DSD (Rates)' button that starts a restart. Its Steps li
- 2026-12-03 github ohshitgorillas/hqptuner 5166cda834134bad: [cadence 5166cda834134bad] On a daemon that offers both WASAPI and ASIO, choosing the direct answer writes no backend. The copy stays on network, but the Backend step lights direct, and driverLit can
