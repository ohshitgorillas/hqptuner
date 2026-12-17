PLAN COMPLETE

Plan: .planning/phases/6/PLAN-1.md

Tasks: 4 of 4

| Task | Commit | Note |
|---|---|---|
| 1 - The fake daemon carries ringlimit on its matrix | 951a768c | readback printed `fresh-absent True adopted True cleared True` (pre-change `adopted False`); make check exit=0 |
| 2 - matrix_ringlimit is a FIELD_MAP field on the live matrix | 9af58d8f | verify printed `2.5 0.25 2`; bite with HEAD presetconf: 2 failed on AssertionError, 1 passed (see deviation); green 3 passed; absent_targets -k matrix_ringlimit 1 passed; make check exit=0; `.filepawl.toml` presetconf.py allowance raised 421 to 422 by hand (owner-approved site) |
| 3 - Clearing matrix_ringlimit removes ringlimit from the live matrix | 28834b91 | verify printed `False False True 0.25`; iir2fir check still prints `iir2fir=""`; bite against Task 2's presetconf: both new tests failed on AssertionError (`ringlimit=""` written), Task 2's 3 passed; green 5 passed; make check exit=0; helper `_clear_ringlimit` in presetconf, `_route` gains one branch; allowance raised 422 to 433 by hand (file's real length) |
| 4 - The live form canary knows the ringlimit form field | 6da059a1 | live canary -k matrix_ringlimit: red before edit (`AssertionError: assert 'matrix_ringlimit' in {...}`), 1 passed after; read-only GETs against loopback hqplayerd; diff is the MATRIX_GLOBALS line plus four to five in the comment; make check exit=0 |

Deviations: [deviation] Task 2 Verify asserted every new test fails on an assertion against the pre-change presetconf; test_a_matrix_without_ringlimit_reads_back_without_one passes pre-change, because an unknown field is trivially absent from read_config. Kept as characterization of behavior (2) and stated here. [deviation] An earlier continuation asserted `filepawl accept` raises the presetconf.py allowance; filepawl never raises an existing allowance. Resolved by the owner's per-site ruling: the entry is edited by hand.

Open items: none
