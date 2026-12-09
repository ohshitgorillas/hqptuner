PLAN CHECKPOINT: blocked

Plan: .planning/phases/6/PLAN-1.md

Tasks: 1 of 4

| Task | Commit | Note |
|---|---|---|
| 1 - The fake daemon carries ringlimit on its matrix | 951a768c | readback printed `fresh-absent True adopted True cleared True` (pre-change `adopted False`); make check exit=0; only tests/support/fake_config_xml.py changed |
| 2 - matrix_ringlimit is a FIELD_MAP field on the live matrix | uncommitted | tests written in tests/matrix/test_ringlimit_field.py; red run 2 failed on assertions, 1 passed; FIELD_MAP entry added after matrix_iir2fir; Verify one-liner printed `2.5 0.25 2`; new tests 3 passed; test_absent_targets -k matrix_ringlimit 1 passed. Blocked before commit: `filepawl check` prints `hqptuner/conf/presetconf.py: grew past allowance (422 > 421); split it` and no `filepawl accept` line; repo CLAUDE.md routes a file under the cap that grew past its allowance to the owner as a blocking question |

Deviations: [deviation] Task 2 Verify asserted every new test fails on an assertion against the pre-change presetconf; test_a_matrix_without_ringlimit_reads_back_without_one passes pre-change, because an unknown field is trivially absent from read_config. It is kept as characterization of behavior (2), exempt from bite under docs/testing.md rule 8, and the exemption is stated here.

Open items: Owner decision needed on the presetconf.py allowance: Task 2 adds 1 line (421 to 422) and Task 3's removal helper adds about 10 more, all below the 500 cap. Working tree holds the uncommitted Task 2 edits to hqptuner/conf/presetconf.py and tests/matrix/test_ringlimit_field.py.
