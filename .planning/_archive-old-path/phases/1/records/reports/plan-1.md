PLAN COMPLETE

Plan: .planning/phases/1/PLAN.md

Tasks: 2 of 2

| Task | Commit | Note |
|---|---|---|
| 1 - A login writes the install's record by its own "save password" choice | 3d80968f | Tests first in tests/api/login/test_login_route.py. Red run against base login.py/connection.py: 8 failed by AssertionError only, on (a) cookie after restart [no-record, ask-record] and 8088 lane on the new pair after restart, (b) record stores password, (c) same-pair save after session login, (d) over a save-record [new-pair, new-host], (h) unwritable record. (e) is the kept save-record-log-in-every-time row, renamed to a single test with its assertion unchanged; (f) unchanged; (g) new and (d) over no-record/ask-record are green on base: characterization, exempt from bite. No pure-function test written (test_login_record.py not created), so no null-stub discharge is owed. Decision unit `login_write` in hqptuner/api/login.py returns `LoginWrite(write: RecordWrite NOTHING/APPLY/STORE, record)`. (h) uses a store directory at mode 0o300, writable but not listable: on base a read-only directory also fails `secret.persist()` and answers the same 500, so it could not discriminate. `scripts/gate.sh make check` exit=0; grep 'never the stored connection record' = 0; changelog line present verbatim; nothing under hqptuner/core/ touched. |
| 2 - The architecture states the login's record rule | f04ddb8b | docs/architecture.md login paragraph rewritten; old-sentence grep = 0; md-softwrap --check exit 0; `scripts/gate.sh make check` exit=0; pre-commit markdown judge passed. |

Deviations: none

Open items: The (h) test relies on `atomicwrite.write` flushing the directory after its rename; the record file is already replaced when that flush fails, so the refusal is answered with the new record on disk. Declined pure-function tests of `login_write` in tests/api/login/test_login_record.py: every behavior is observed at the REST lane, which the restart and cookie behaviors need anyway.
