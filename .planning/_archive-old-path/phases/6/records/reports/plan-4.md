PLAN COMPLETE

Plan: /home/atom/dev/hqptuner/.planning/phases/6/PLAN-4.md

Tasks: 2 of 2

| Task | Commit | Note |
|---|---|---|
| 1 - The matrix spec documents ringlimit | ec0c8867 | Row added after IIR to FIR; the `(6.3 form)` marker the Action named was dropped because the md-trivia pre-commit judge flagged it as "version stamp on fact" |
| 2 - Announce the Max pre-ringing control in the changelog | 060a25e1 | D-10 line added verbatim after the parametric EQ line; check_changelog.py exit 0; `scripts/gate.sh make check` exit=0 on the finished phase; `git diff --diff-filter=M --name-only 9d3f03e7..HEAD -- tests/` lists exactly tabmap.test.js, test_live_forms.py and fake_config_xml.py |

Deviations: none

Open items: the `## Wire truth (live 6.0.4 form)` heading still names the 6.0.4 form while the new `ringlimit` row comes from HQPlayer 6.3's form; the row carries no version marker because md-trivia rejects one, and the plan forbids touching the heading line.
