VENV := .venv/bin

.PHONY: lint jscpd lint-js pytest-offline test test-calls test-live test-e2e test-js check manual mutate

lint:
	$(VENV)/ruff check hqptuner tests scripts
	$(VENV)/black --check hqptuner tests scripts
	$(VENV)/xenon --max-absolute B --max-average A --max-modules A hqptuner
	$(VENV)/vulture
	$(VENV)/mypy
	$(VENV)/lint-imports
	$(VENV)/python scripts/gates/testing/check_test_assertions.py $$(git ls-files 'tests/*.py')
	$(VENV)/python scripts/gates/testing/check_test_clocks.py $$(git ls-files 'tests/*.py')
	$(VENV)/python scripts/gates/testing/check_no_copy_assertions.py $$(git ls-files 'tests/*.py')
	$(VENV)/python scripts/gates/check_spelling.py $$(git ls-files)
	$(VENV)/python scripts/gates/check_doc_refs.py $$(git ls-files '*.py' '*.js' '*.sh' '*.json' '*.css' '*.html' '*.txt' '*.webmanifest' | grep -v 'static/vendor/')
	$(VENV)/python scripts/gates/check_docs.py .
	git log -1 --format=%B | $(VENV)/python scripts/gates/check_commit_msg.py -
	$(VENV)/python scripts/gates/check_changelog.py CHANGELOG.md
	$(VENV)/python scripts/gates/check_gates_wired.py
	$(VENV)/python scripts/gates/check_config_copies.py
	$(VENV)/python scripts/gates/testing/check_e2e_isolation.py
	$(VENV)/python scripts/gates/check_openapi.py
	$(VENV)/python scripts/gates/check_container_env.py
	$(VENV)/python scripts/gates/check_metadata.py
	$(VENV)/python scripts/gates/check_lifecycle_names.py $$(git ls-files 'hqptuner/*.py' 'tests/*.py')
	$(VENV)/python scripts/gates/check_field_structure.py $$(git ls-files 'hqptuner/*.py')
	$(VENV)/python scripts/gates/check_store_flags.py $$(git ls-files 'hqptuner/static/*.js')
	$(VENV)/filepawl check

# Frontend gates, one-for-one with the Python ones above: eslint (ruff),
# prettier (black), tsc --checkJs (mypy), knip (vulture). The complexity ceiling
# lives in eslint.config.js and matches xenon --max-absolute B. The stylesheet is
# split by concern under static/css/ and the `<link>` order in index.html is the
# cascade order.
#
# There are two tsc invocations because the trees run in different places.
# jsconfig.json covers the browser tree: DOM libs, no node types. tsconfig.node.json
# covers the CLI tools under scripts/, which need @types/node and would otherwise
# resolve `process`, `Buffer` and `node:*` imports to nothing. Same compiler
# options otherwise, strict included — neither tree gets a weaker standard.
#
# vendor/ is upstream and exempt from every gate.
#
# jscpd is the one gate here that is not frontend-only: it reads Python, JS and
# CSS. It lives under this target rather than `lint` because it is an npx tool,
# and `lint` is the venv-only half that has to stay runnable with no
# node_modules installed. Its whole configuration (paths, formats, vendor
# exclusion, threshold) is in .jscpd.json. The `jscpd` target runs it once per
# format in that file's list, each run judged against the threshold alone, so a
# format with little duplication cannot dilute one with a lot. Every run goes
# ahead even after one fails, so each format's result is printed, and the
# target fails when any run did. The jscpd pre-commit hook runs this target.
JSCPD_FORMATS = $(shell node -p "require('./.jscpd.json').format.join(' ')")

jscpd:
	status=0; for format in $(JSCPD_FORMATS); do npx jscpd --format $$format || status=1; done; exit $$status

lint-js: jscpd
	npx eslint .
	npx prettier --check "hqptuner/static/**/*.js" "tests/js/**/*.js" "eslint-rules/*.js" eslint.config.js jsconfig.json tsconfig.node.json knip.json .jscpd.json types/vendor.d.ts
	npx tsc -p jsconfig.json
	npx tsc -p tsconfig.node.json
	npx knip
	$(VENV)/python scripts/gates/css/check_css_tokens.py $$(git ls-files 'hqptuner/static/css/*.css')
	$(VENV)/python scripts/gates/css/check_css_cards.py $$(git ls-files 'hqptuner/static/css/*.css')
	$(VENV)/python scripts/gates/css/check_css_classes.py
	$(VENV)/python scripts/gates/css/check_css_dead.py
	$(VENV)/python scripts/gates/css/check_css_dirty.py
	$(VENV)/python scripts/gates/check_control_catalog.py
	$(VENV)/python scripts/gates/check_static_clocks.py $$(git ls-files 'hqptuner/static/*.js')

# The marker selection of each pytest suite, every marker name spelled once:
# test-e2e runs the e2e tests alone, test-live runs everything else, and the
# offline suite is that less the live-marked tests.
E2E_MARKERS := e2e
LIVE_MARKERS := not $(E2E_MARKERS)
OFFLINE_MARKERS := not live and $(LIVE_MARKERS)

# The offline suite. Its command is written here and copied into the check job
# of .github/workflows/check.yml. `test` runs it before the gates that read its
# reports. The pytest-offline pre-commit hook runs this target alone, since
# pre-commit runs each of those gates as a hook of its own.
pytest-offline:
	PYTHONPATH=scripts:scripts/pytest_plugins:$$PYTHONPATH $(VENV)/pytest -m "$(OFFLINE_MARKERS)" -q --cov=hqptuner --cov-branch --cov-report=json:.coverage.json -p idle_probe -p clock_probe -p run_stamp -p suite_deadline --cov-report=term-missing --junitxml=.pytest-junit.xml

# The run stamp records when the run started, and the first recipe line of
# `test` refuses any report older than it or missing
# (scripts/gates/testing/check_fresh_reports.py): a run that was aborted or
# crashed leaves the previous run's reports behind, and the gates after it
# would pass on those. The coverage floor is per file and lives in the gate on
# the second line, not in --cov-fail-under, so a failing suite reports first.
# The run stamp carries the CPU the run spent, this process's plus its reaped
# children's; the third line holds that figure to a bar a green run never
# raises (scripts/gates/testing/check_suite_time.py), one per branch, so host
# load does not move it; a branch with none is judged against the bar of the
# recorded branch nearest it in history, and the bars of deleted branches are
# removed on every run. A refusal says where the CPU went, from each test's CPU
# the idle probe records. The idle probe measures each test's wall time less its CPU time
# less the time every thread of the process waited for a CPU, sampled at the
# test's start, either side of its call and at its end, and writes a second
# report; the fourth line fails any test whose reading rises more than 40 ms
# over its previous one on the branch, or exceeds 40 ms with none, and records
# only the readings that passed (scripts/gates/testing/check_idle.py).
# That reading counts every delay a shared runner adds, so CI sets
# IDLE_GATE=off. The next line reads no report: it runs each test file that
# differs from HEAD alone, twice in one process, and refuses any test over
# 36,000 Python function calls in the second pass, a count of work done that is
# the same on any machine (scripts/gates/testing/check_test_calls.py);
# `make test-calls` runs it over every test file. The clock probe records each
# real-clock timeout that ran out, a reading the same on any machine, and the
# sixth line refuses any test with one (scripts/gates/testing/check_clock_waits.py).
# The suite deadline aborts a run still going 10 s past the wall time of the run
# that set the third line's bar, so a hung suite fails instead of hanging.
IDLE_GATE ?= on

test: pytest-offline
	$(VENV)/python scripts/gates/testing/check_fresh_reports.py
	$(VENV)/python scripts/gates/testing/check_coverage_floor.py
	$(VENV)/python scripts/gates/testing/check_suite_time.py
	$(if $(filter off,$(IDLE_GATE)),,$(VENV)/python scripts/gates/testing/check_idle.py)
	$(VENV)/python scripts/gates/testing/check_test_calls.py
	$(VENV)/python scripts/gates/testing/check_clock_waits.py

test-calls:
	$(VENV)/python scripts/gates/testing/check_test_calls.py --all

test-live:
	$(VENV)/pytest -m "$(LIVE_MARKERS)" -q

test-e2e:
	$(VENV)/pytest -m $(E2E_MARKERS) --no-cov -q

# --import installs tests/js/vendor-resolve.js, which reads the importmap out of
# hqptuner/static/index.html and resolves the bare specifiers (preact, htm,
# @preact/signals, ...) to the vendored bundles — the same files the browser
# loads. Without it any module importing them fails to resolve.
# Explicit file list, not `tests/js/`: node's test runner rejects a bare
# directory argument here (ERR_UNSUPPORTED_DIR_IMPORT), hook or no hook.
#
# Coverage thresholds are global — node has no per-file peer to the Python
# suite's check_coverage_floor.py. The tests/ and vendor/ exclusions leave the
# tree we actually own: our own suites are not code under test, and the vendored
# preact/htm bundles are not ours to cover.
test-js:
	node --experimental-test-coverage \
	  --test-coverage-exclude='tests/**' \
	  --test-coverage-exclude='**/vendor/**' \
	  --test-coverage-lines=95 \
	  --test-coverage-branches=90 \
	  --test-coverage-functions=85 \
	  --import ./tests/js/support/vendor-resolve.js --test tests/js/*/*.test.js tests/js/*/*/*.test.js tests/js/*/*/*/*.test.js

check: lint lint-js test test-js

# Pre-parse the vendored Signalyst docs into docs/official/manual/ — one file per
# manual subsection plus an index, so an agent reads the section it needs
# instead of pdftotext'ing all 65 pages into context. Output is gitignored
# (derived from copyrighted material) and rebuilt from docs/official/hqplayer6desktop-manual.pdf
# on demand; deliberately not part of `check`, which must stay runnable without
# a copy of the manual in place.
manual:
	$(VENV)/python scripts/build_manual.py

# Mutation testing — a periodic health check on the SUITE, deliberately absent
# from `check` above and from the pre-commit hooks. It breaks the code on
# purpose, one edit at a time, and reports how many of those breakages the tests
# noticed; a surviving mutant is a line no test constrains. The whole package
# takes hours, so scope it while working:
#
#     make mutate                                    # everything under hqptuner/
#     make mutate MUTATE='hqptuner.presets.store.presets.*'    # one module
#
# MUTATE is an fnmatch pattern over mutant names (module dotted path, function,
# counter), so the trailing `.*` is load-bearing: a bare module name matches no
# mutant and mutmut asserts rather than running.
#
# `mutmut run` exits non-zero when mutants survive, which is the normal outcome
# and not a reason to skip the report — hence the leading `-`. Scope and pytest
# arguments live in pyproject.toml under [tool.mutmut]; the working copies go in
# the gitignored mutants/ directory.
# mutants/ is rebuilt from scratch every run: mutmut copies a file only when
# its target is absent, so a copy left by an older layout keeps stale modules
# (a tests/fake_http.py that pythonpath then shadows the current one with).
mutate:
	rm -rf mutants
	-$(VENV)/mutmut run $(MUTATE)
	$(VENV)/mutmut results
