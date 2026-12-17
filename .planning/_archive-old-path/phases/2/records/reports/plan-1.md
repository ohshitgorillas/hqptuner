PLAN COMPLETE

Plan: .planning/phases/2/PLAN-1.md

Tasks: 4 of 4

| Task | Commit | Note |
|---|---|---|
| 1 - The core answers which host the environment pins | 7c0bec38 | `pinned_host()` added; one parametrized test (pinned, unset, blank). Bite discharged statically: against the null stub (answers None on every path, run before the body was written) the pinned case failed by assertion `assert None == '192.0.2.7'`; unset and blank passed the stub, and the blank case fails an implementation answering the raw variable. `pinned_mismatch` body and its cases unchanged. First commit attempt was refused by filepawl (unset and blank as separate tests "asserts only an absent value"); the three cases were folded into one parametrized test before any commit landed. |
| 2 - Health carries the pinned host address | c7d2e724 | `HealthReport.pinned_host`, null when unpinned. Red run before the route change: both cases failed by assertion (field absent). The pinned case pins `127.0.0.1`, the host the fixture's login checks, since `unserved_login` logs in at `cfg.hqp_host`. `docs/openapi.json` regenerated and prettier-formatted; check_openapi exits 0. |
| 3 - A login under a host pin uses the pinned host | 5b2baba1 | `_login_host` picks `cfg.hqp_host` under a host pin, else today's `checked_host(...)`. Parametrize list lost only `"host"`. Two new tests red by assertion against the old login: `(403, False) == (200, True)` and `(403, None) == (200, '127.0.0.1')`. Verify run: 130 passed. Docstrings of `login`, `LoginBody`, `LoginValuesPinnedError` and the `record_from` comment state the current rule; openapi regenerated; xenon passes. |
| 4 - The architecture states the host-pin rule for a login | 65882680 | Both greps print 0; `pinned host` on line 47; md-softwrap check exit 0; `scripts/gate.sh make check` exit=0. A first pass edited the file from the shell; it was reverted with `git checkout` and redone with `Edit` before the gates ran. |

Deviations: none

Open items: under a host pin the login does not run `checked_host` on the pinned value itself (the plan's rule: `host_invalid` only when no host is pinned); before, an omitted host ran the check on the pin. A malformed pin now reaches `check_pair` rather than answering `host_invalid`.
