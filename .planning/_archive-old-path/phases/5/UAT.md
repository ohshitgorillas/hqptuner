---
status: testing
phase: 5
fields_version: 1
started: 2026-12-09
updated: 2026-12-09
---

## Items

### 1. p=l and p=m sections raise no issue
expected: In the stage editor, a section of any IIR type, biquad included, carrying p=l or p=m shows no issue, and its chip is not marked bad
criterion: AC1
status: pass
first_pass: pass
source: verifier
evidence: matrixspec.js:188; FlowRow.js:88; eqlab tests over all 11 types pass; hqptuner tests ok 1731 and ok 1953; spot-check peak/biquad/lp1 chips not bad.

### 2. Bad p values are flagged
expected: A section carrying p with any other value (p=L, p=x) shows an issue, and its chip is marked bad
criterion: AC2
status: pass
first_pass: pass
source: verifier
evidence: matrixspec.js:188; eqlab tests p=L/M/x/0/empty/bare pass; spot-check FlowRow chip bad true for p=L and p=x, StageEditor shows mtx-issues for p=L.

### 3. Editing another argument keeps p
expected: After another argument of a p=l or p=m section is edited in the stage editor, its text still carries the same p value
criterion: AC3
status: pass
first_pass: pass
source: verifier
evidence: matrixspec.js:270 order includes p; StageEditor.js:242-246 commit path; eqlab edit tests pass; spot-check q edit keeps p=m.

### 4. Type switch and EQ Assistant amend keep p
expected: After a p=l or p=m section's type is switched in the stage editor, or amended through the EQ Assistant, its text still carries the same p value
criterion: AC4
status: pass
first_pass: pass
source: verifier
evidence: editedStage on type commit; eqtools_mcp.py:99 -> vendored eqlab.js -> applyChanges -> amendOne -> editedStage; eqlab type-switch and amend tests pass; spot-checks keep p=l.

### 5. p select sets, changes and clears p
expected: The stage editor's p select writes p=l or p=m into the section text, and none removes p
criterion: AC5
status: pass
first_pass: pass
source: verifier
evidence: StageEditor.js:165-180; stageeditor-phase.test.js three tests ok 2048-2050 in gate log.

### 6. Submodule on eqlab master with the fix, gates green
expected: hqptuner's eqlab submodule pointer names an eqlab master commit carrying the fix, existing tests pass unedited except D-10's reshaped count pins, and make check is green
criterion: AC6
status: pass
first_pass: pass
source: verifier
evidence: submodule 93adab8 = eqlab master; eqlab tests additions only; hqptuner test edits limited to D-10 count pins and comments; make check exit=0 /tmp/gate-make-P6S55CUS.log.

### 7. Changelog line verbatim
expected: CHANGELOG.md [Unreleased] holds '- **Parametric EQ stages can now be linear or minimum phase.**' under ### Added verbatim, and no other line for it
criterion: AC7
status: pass
first_pass: pass
source: verifier
evidence: CHANGELOG.md:10 under [Unreleased] ### Added; b3afe624 adds exactly that one line.

## Summary

total: 7
passed: 7
failed: 0
pending: 0
skipped: 0
blocked: 0
reworked: 0
