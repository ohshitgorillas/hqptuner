PLAN CHECKPOINT: blocked

Plan: .planning/phases/6/PLAN-1.md

Tasks: 1 of 4

| Task | Commit | Note |
|---|---|---|
| 1 - The fake daemon carries ringlimit on its matrix | 951a768c | readback printed `fresh-absent True adopted True cleared True` (pre-change `adopted False`); make check exit=0; only tests/support/fake_config_xml.py changed |
| 2 - matrix_ringlimit is a FIELD_MAP field on the live matrix | uncommitted | Working-tree edits verified present and kept: FIELD_MAP entry `"matrix_ringlimit": ("matrix", "ringlimit")` after matrix_iir2fir (presetconf.py 421 to 422 lines), tests/matrix/test_ringlimit_field.py with 3 tests. Blocked before commit: the owner's "Accept the growth" ruling cannot be carried out with `filepawl accept`. Ran `filepawl accept hqptuner/conf/presetconf.py` (rc=1) and `filepawl accept --reason ... hqptuner/conf/presetconf.py` (rc=1); both print `hqptuner/conf/presetconf.py: grew past allowance (422 > 421); split it`. The installed filepawl's length gate (`filepawl/gates/length.py` `accept`) is documented "Never raises an entry ... a file that grew keeps its entry, and the finding survives the run": accept only adds, lowers or drops. The --reason run wrote a reason onto the entry in `.filepawl.toml`; that was reverted with `git checkout -- .filepawl.toml`, so `.filepawl.toml` is unchanged. `filepawl check` runs in `make check` (Makefile:27) and pre-commit (`.pre-commit-config.yaml:229`), so Task 2 cannot commit green. |

Deviations: [deviation] Task 2 Verify asserted every new test fails on an assertion against the pre-change presetconf; test_a_matrix_without_ringlimit_reads_back_without_one passes pre-change, because an unknown field is trivially absent from read_config. It is kept as characterization of behavior (2), exempt from bite under docs/testing.md rule 8, and the exemption is stated here. [deviation] The continuation asserted `filepawl accept` raises the presetconf.py allowance to follow the file; filepawl never raises an existing allowance by design. Nothing was changed to work around it.

Open items: Owner decision needed on how the presetconf.py allowance is raised. Options seen: (a) the owner raises the `hqptuner/conf/presetconf.py` entry in `.filepawl.toml` by hand (the file says "Do not edit; run `filepawl accept`", and `.filepawl.toml` is outside this plan's lease), to 422 now and again after Task 3's helper (about 10 more lines, below the 500 cap); (b) the owner authorizes the executor to make that edit and adds `.filepawl.toml` to the lease; (c) keep presetconf.py at 421 lines by making room elsewhere in the file, which is a code change the plan did not name. Working tree holds the uncommitted Task 2 edits to hqptuner/conf/presetconf.py and tests/matrix/test_ringlimit_field.py.
