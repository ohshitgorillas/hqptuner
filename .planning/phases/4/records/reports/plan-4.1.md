PLAN CHECKPOINT: structural

Plan: .planning/phases/4/PLAN-4.md

Tasks: 0 of 2
| Task | Commit | Note |
|---|---|---|
| 1 - HF filter descriptions are looked up by engine name | none (staged, uncommitted) | Implemented and staged: `desc: "config_name"` on `schema.junk_filter`, `configProse` own-key lookup in `prose.js`, settings.json keys re-keyed to engine names (keys only, texts unchanged), schema and liveModel comments state the name lookup. New `tests/js/store/prose-hffilter.test.js`: 4 tests red at HEAD by assertion ("Decoy at position ..."), 4 green after. Pins (prose-options, prose-notes, combobox-plainquiet, liveplayback, livecombobox, liveblocks) 94 pass. `scripts/gate.sh make check` exit=0 (new file untracked then). Commit refused by pre-commit filepawl tree gate: `tests/js/store: 31 files, cap 30`. |
| 2 - The four new HF filters carry the owner's descriptions | not started | |


Deviations: [deviation] The plan's lease places the new test at `tests/js/store/prose-hffilter.test.js`; that directory is at its filepawl cap of 30 files, so adding it fails the pre-commit filepawl tree gate (`tests/js/store: 31 files, cap 30`). Meeting the gate needs a path outside the lease. Nothing committed.

Open items: Test-input fixtures in `tests/js/support/wire/livepresetwire.js:128`, `tests/js/components/live/livecombobox.test.js:79` and `tests/js/components/live/liveblocks.test.js:83` still key junk_filter prose by index (`{ 0: "None." }`); no assertion reads it and the tests pass, so left unchanged.
