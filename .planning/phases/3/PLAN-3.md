---
phase: 3
plan: 3
depends_on: [1, 2]
requirements: []
files:
  - docs/architecture.md
  - docs/matrix-spec.md
---

# Phase 3: One state folder setting - Plan 3: Architecture and matrix spec

## Goal

An appliance or packager points HQPTuner at one writable folder and every file HQPTuner writes lands there.

## Must be true when done

- `docs/architecture.md` §5.6 names `HQPTUNER_STATE_DIR` and states where stores live with it set and unset.
- `docs/matrix-spec.md` names neither `HQPTUNER_MATRIX_MODE_FILE` nor `HQPTUNER_DESCRIPTION_FILE`.

## Context

- Locked: D-08 (architecture §5.6, matrix-spec lines naming the two variables). D-09 (README row) and D-10 (changelog line) land in Plan 1 Task 3, the commit that changes the behavior (CONTRIBUTING.md: same commit).
- Markdown is written with `Edit`, soft-wrapped one paragraph per line. The triviajudge hooks judge every added markdown line.
- Depends on Plans 1 and 2 so §5.6's sentence "The image sets the folder to `/state`" and the rest of the rule describe the tree as it stands.

## Tasks

### Task 1: Architecture §5.6 states the folder rule

- **Files:** docs/architecture.md
- **Reads:** docs/architecture.md#5.6 Where stores live
- **Decisions:** D-01, D-03, D-05, D-08
- **Action:** Rewrite the first paragraph of §5.6 "Where stores live" to state the following as normative rule:
  - `HQPTUNER_STATE_DIR` names one folder, and every store lands flat in it under its own name, with `login-secret.key` beside the connection record. The folder need not exist beforehand.
  - With the variable unset or empty, a checkout keeps every store, `backups/` and `presets/` included, under `state/` beside the package. A frozen build keeps them under the platform's per-user data directory (`hqptuner/paths.py`). A set folder wins in a frozen build too.
  - The image sets the folder to `/state`.
  - `HQPTUNER_DEBUG_LOG` and `HQPTUNER_JUNKCAL_DIR` stay off unless set, and the folder does not switch them on.
  - Keep the bundled `data/*.json` sentence and the Linux unit's `/var/lib/hqptuner` sentence.
  - Drop "A checkout and the container keep the paths written here", which the new rule replaces.
  - Leave the second paragraph (atomic writes) unchanged.
  - Present tense, no history (triviajudge).

  §5.6 changes a normative rule, so the commit message carries the decision (repo `CLAUDE.md`).
- **Verify:** `grep -c HQPTUNER_STATE_DIR docs/architecture.md` prints at least 1. Today it prints 0. `.venv/bin/python .claude/hooks/md-softwrap.py --check docs/architecture.md` passes, and so does the doc-refs gate inside `scripts/gate.sh make check`.

### Task 2: The matrix spec stops naming the removed variables

- **Files:** docs/matrix-spec.md
- **Reads:** docs/matrix-spec.md
- **Decisions:** D-08
- **Action:** In the switcher paragraph, remove `` `HQPTUNER_MATRIX_MODE_FILE`, `` from the parenthetical. In the profile-description paragraph, remove `` , `HQPTUNER_DESCRIPTION_FILE` `` from its parenthetical. The module paths and routes stay. Reword nothing else on either line.
- **Verify:** `grep -c 'HQPTUNER_MATRIX_MODE_FILE\|HQPTUNER_DESCRIPTION_FILE' docs/matrix-spec.md` prints 0. Today it prints 2. `.venv/bin/python .claude/hooks/md-softwrap.py --check docs/matrix-spec.md` passes. `scripts/gate.sh make check` is green.
