# Phase 3: One state folder setting - Context

Gathered: 2026-12-06

Feeds: /cad-plan 3

## Scope boundary

In: a new `HQPTUNER_STATE_DIR` setting naming one writable folder that holds every store in `Config.STORES` and `login-secret.key`; removal of the nine per-store variables; a source run with nothing set keeping every store, `backups` and `presets` included, under `state/`; the Dockerfile pinning `HQPTUNER_STATE_DIR=/state` alone and `scripts/gates/check_container_env.py` requiring it; `tests/conftest.py` and `tests/e2e/support/stack.py` redirecting the folder; tests pinning per-store variables replaced tests-first; `docs/architecture.md` §5.6, the `HQPTUNER_*_FILE` mentions in `docs/matrix-spec.md`, the README configuration table and the owner's changelog line.

Out: `HQPTUNER_DATA_DIR` (bundled read-only JSON, unchanged); `HQPTUNER_DEBUG_LOG` and `HQPTUNER_JUNKCAL_DIR` (stay off when unset, never defaulted into the folder); `packaging/linux/hqptuner.service` and its `XDG_DATA_HOME=/var/lib` route to `/var/lib/hqptuner`; the macOS and Windows packaging; moving files an existing install already wrote; telling Small Green Computer about the change (the owner emails them).

Deferred: None

Plan shape: multiple plans (owner: "Big", planning splits the work inside this phase).

Roadmap drift: ROADMAP.md Phase 3 success criterion 2 ("A per-store variable that is set still wins over the folder") and criterion 3 ("every store defaults where it does today") no longer match D-02 and D-03; `/cad-phase edit 3` brings them in line. REQUIREMENTS.md holds no row for this phase.

## Durable decisions

- D-01 (Setting): `HQPTUNER_STATE_DIR`, read into a `Config` field named `state_dir`, names one folder; every store lands flat in it under its `Store.name` (`<folder>/connection.json`, `<folder>/backups`, `<folder>/presets`, ...), and `login-secret.key` stays beside the connection file, so in the folder. The folder need not exist beforehand. Rejected: `HQPTUNER_HOME`, `HQPTUNER_WRITABLE_DIR`; mirroring the old checkout split under the folder. Evidence: `hqptuner/config.py:31-51`, `:242-252`, `hqptuner/api/factory.py:86`, `Dockerfile:39-47`, `scripts/gates/testing/check_e2e_isolation.py:37-66`, store `mkdir(parents=True, exist_ok=True)` at `hqptuner/core/connection.py:132`, `hqptuner/core/login.py:83`; owner answer 2026-12-06.
- D-02 (Per-store variables removed): `HQPTUNER_BACKUP_DIR`, `HQPTUNER_PRESET_DIR`, `HQPTUNER_LIVE_PRESET_FILE`, `HQPTUNER_FAVORITES_FILE`, `HQPTUNER_DESCRIPTION_FILE`, `HQPTUNER_NARROWING_FILE`, `HQPTUNER_MATRIX_MODE_FILE`, `HQPTUNER_AUTOPILOT_FILE` and `HQPTUNER_CONNECTION_FILE` are no longer read. The image, conftest and the e2e stack, their only users in the repo, switch to the folder; the owner tells Small Green Computer to switch its units. Rejected: keeping them as overrides that win over the folder (ROADMAP criterion 2). Evidence: `hqptuner/config.py:136`, `:169-202`, `tests/conftest.py:46-56`, `tests/e2e/support/stack.py:194-202`, `README.md:285-289`; owner ruling 2026-12-06.
- D-03 (Default with nothing set): a source run keeps every store, `backups` and `presets` included, under `state/` beside the package, so the old repo-root `backups/` and `presets/` are no longer read; a frozen build keeps `user_data_dir()`. When set, the folder wins in a frozen build too. An empty value counts as unset. Rejected: keeping the checkout's split between `state/` and the repo root. Evidence: `hqptuner/config.py:38-51`, `:59-65`, `hqptuner/paths.py:45-51`, `docs/architecture.md:159`; owner answer 2026-12-06.

## Decisions

- D-04 (Writes that follow a store): parked filter uploads (`backup_dir/pending-filters`), dated safety copies, preset `store.json`/`active.json` and atomic-write temp files follow their store and get no handling of their own. Evidence: `hqptuner/presets/presetops.py:189`, `:343-347`, `hqptuner/presets/store/filterpark.py:31`, `hqptuner/atomicwrite.py:42`, `hqptuner/presets/store/export.py:67-68`.
- D-05 (Opt-in subsystems): `HQPTUNER_DEBUG_LOG` and `HQPTUNER_JUNKCAL_DIR` stay off when unset; setting the folder never switches them on. Evidence: `hqptuner/config.py:214-223`, `hqptuner/audit.py:207`, `hqptuner/core/junkcal.py:109`.
- D-06 (Image and its gate): the Dockerfile's nine per-store pins are replaced by `HQPTUNER_STATE_DIR=/state`; `scripts/gates/check_container_env.py` requires `STATE_DIR` pinned and accepts a value of exactly `/state` as inside `/state`. Owner-approved with the decisions in this pass; no `EXEMPT` entry is added. Evidence: `Dockerfile:39-47`, `scripts/gates/check_container_env.py:38-42`, `:116-119`.
- D-07 (Tests): `tests/conftest.py` and `tests/e2e/support/stack.py` redirect `HQPTUNER_STATE_DIR` to tmp; tests that pin per-store variables or the old defaults (`tests/test_frozen_paths.py`, `tests/gates/test_container_env.py`) are replaced by tests-first tests red against current code, never edited to pass. A new default test clears the conftest guard's variables first (`tests/test_frozen_paths.py` `_clear_hqptuner_env` is the pattern). Evidence: `tests/conftest.py:46-56`, `:86-103`, `tests/test_frozen_paths.py:40-49`, `:156-169`, `docs/testing.md` rule 8.
- D-08 (Docs): `docs/architecture.md` §5.6 "Where stores live" states the folder rule and the new defaults; `docs/matrix-spec.md:21` and `:41` stop naming `HQPTUNER_MATRIX_MODE_FILE` and `HQPTUNER_DESCRIPTION_FILE`. Evidence: `docs/architecture.md:157-159`, `docs/matrix-spec.md:21`, `:41`.
- D-09 (README): the configuration table loses the `HQPTUNER_BACKUP_DIR`, `HQPTUNER_PRESET_DIR`, `HQPTUNER_LIVE_PRESET_FILE`, `HQPTUNER_FAVORITES_FILE` and `HQPTUNER_AUTOPILOT_FILE` rows and gains the owner's row, verbatim: ``| `HQPTUNER_STATE_DIR` | `state/` in a checkout, the user's data folder in the apps | Writable folder for everything HQPTuner saves |``. Evidence: `README.md:284-289`; owner approval in this pass.
- D-10 (Changelog): `CHANGELOG.md` `[Unreleased]` gains a `### Changed` section with the owner's line, verbatim: `- **HQPTuner's state folder location can now be defined** through an environment variable. This replaces defining each file's location.` Evidence: `CHANGELOG.md:5-11`; owner approval in this pass. [corrected by plan-1 deviation: the changelog-trivia judge refused the second sentence, and the owner-approved line `- **HQPTuner's state folder location can now be defined** through an environment variable.` shipped instead]

## Acceptance criteria

- [ ] AC1: With only `HQPTUNER_STATE_DIR` set, every store in `Config.STORES` and `login-secret.key` resolve to `<folder>/<store name>`, from source and in a frozen build. (ci: check)
- [ ] AC2: With `HQPTUNER_STATE_DIR` unset or empty, a source run resolves every store, `backups` and `presets` included, to `state/<store name>` beside the package, and a frozen build resolves every store to the user data folder as today. (ci: check)
- [ ] AC3: Setting any of the nine former per-store variables (for example `HQPTUNER_CONNECTION_FILE`) changes no store's path. (ci: check)
- [ ] AC4: With only `HQPTUNER_STATE_DIR` set to a writable folder, a "save password" login answers 200 and writes `connection.json` and `login-secret.key` in that folder and nowhere else. (ci: check)
- [ ] AC5: The Dockerfile's only store setting is `HQPTUNER_STATE_DIR=/state`, and every store resolves to the same `/state/...` path the image's nine pins gave before this phase. (ci: check)
- [ ] AC6: `CHANGELOG.md` `[Unreleased]` `### Changed` holds `- **HQPTuner's state folder location can now be defined** through an environment variable. This replaces defining each file's location.` verbatim; `README.md`'s configuration table holds ``| `HQPTUNER_STATE_DIR` | `state/` in a checkout, the user's data folder in the apps | Writable folder for everything HQPTuner saves |`` and no row for a removed variable; `docs/architecture.md` §5.6 names `HQPTUNER_STATE_DIR`. (ci: check)

## Flagged assumptions

- The pre-commit `changelog-trivia` judge accepts the D-10 line - Likely; if wrong: the commit is refused and the owner rules, as in phase 2.
- No write site outside the stores, `login-secret.key`, the audit log and the junkcal capture exists in `hqptuner/` - Likely (analyzer grep for `mkdir`, `write_text`, write-mode `open`, `mkstemp`, `FileHandler`); if wrong: that file stays outside the folder and AC4's "nowhere else" fails.
- The `gauntlet/specs/approved/*.txt` files that name per-store variables are history and stay untouched - Likely; if wrong: the planner adds them to D-08.
