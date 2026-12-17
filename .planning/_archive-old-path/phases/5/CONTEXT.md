# Phase 5: EQ sections keep their phase choice - Context

Gathered: 2026-12-08

Feeds: /cad-plan 5

## Scope boundary

In: HQPlayer 6.3's per-section `p` argument (`p=l` linear phase, `p=m` minimum phase, manual §7.3 p. 50) in eqlab `core/matrixspec.js`: validation accepts it on every IIR type and flags any other value, editing a section keeps it, and the stage editor gets a `p` select. The fix is an eqlab commit taken into hqptuner by a submodule pointer bump. The owner's changelog line.

Out: the Python backend, which passes `process` through as an opaque string; code that generates stages (`newStage`, `bandToStage`, REW/AutoEq import, crossfeed and binaural compilers), which never writes `p`; REW export, whose format has no token for `p`; the response plot, which keeps drawing minimum-phase biquad phase; unknown arguments other than `p`, which editing still drops.

Deferred: None.

Plan shape: multiple plans (owner: "Big", planning splits the work inside this phase).

## Durable decisions

- D-01 (Where the fix lands): the fix is committed in upstream `~/dev/eqlab` on `master`, on top of `863e229`, and hqptuner's eqlab submodule pointer is bumped to it locally; the bump also carries eqlab's 2 unpushed commits (`fadc6a9`, `863e229`), which touch only `src/` and `tests/`. The eqlab push happens only on the owner's word and is a prerequisite of any hqptuner ship. Rejected: a commit on the pinned `4e24b8d` inside the submodule, which diverges from upstream `master`. Evidence: `.gitmodules`, submodule pin `4e24b8d` (`e6cf2d7a`), `submodules: true` in `.github/workflows/check.yml:24,91`, `docker.yml:36`, `release.yml:52,294,433`; owner answer 2026-12-08.
- D-02 (Stage editor control): the stage editor gets a `p` select modeled on RIAA's `subsonic` select (`RiaaEditor`), labeled `p`, with options `none`, `linear` and `minimum`; `none` removes `p`. Label and options are utility strings the owner corrects in the browser. Rejected: preserving `p` with no control. Evidence: `hqptuner/static/components/matrix/StageEditor.js:150,187-198`; owner answer 2026-12-08 ("yes we fucking should").

## Decisions

- D-03 (Backend): all `p` handling lives in eqlab `core/matrixspec.js`; the Python backend needs no change. Evidence: `hqptuner/conf/matrixpayload.py:165-169`, `hqptuner/conf/xmledit.py:174`, `hqptuner/static/store/resolve.js:93-100`.
- D-04 (Types): `p` is accepted on all 11 IIR types, biquad included, since §7.3 describes the whole plugin as "parametric EQ based on IIR biquad filters". Evidence: `docs/official/manual/07-03-iir-plugin.txt:2`, `:39`, `hqptuner/static/vendor/eqlab/core/matrixspec.js:124-136`.
- D-05 (Bad values): a `p` value other than lowercase `l` or `m` reports the issue `p must be l (linear) or m (minimum)`, owner text verbatim; `p` is exempt from the number check. Evidence: `docs/official/manual/07-03-iir-plugin.txt:44` ("Syntax is case sensitive!"), `matrixspec.js:139`, `:155-160`, `:182-189`; owner approval 2026-12-08.
- D-06 (Where issues show): the validation change clears or raises the issue everywhere it renders: the stage editor issue line, the chip's `bad` state class and the raw editor issue line. Evidence: `StageEditor.js:246,261`, `hqptuner/static/components/matrix/FlowRow.js:88,103,121,132`.
- D-07 (Preservation): `editedStage` keeps `p` at a fixed place in its canonical order, after `g` and before the biquad coefficients, so search cache keys stay stable. Evidence: `matrixspec.js:265-275`, `hqptuner/static/vendor/eqlab/src/search/search.js:64-70`.
- D-08 (Same-cause paths): the `editedStage` fix covers stage editor field edits, the stage editor type switch and the EQ Assistant amend (`~/dev/CLAUDE.md` 10.2); the BandStrip slider path already keeps `p`. Evidence: `hqptuner/static/vendor/eqlab/src/chain.js:326`, `StageEditor.js:229`, `hqptuner/static/components/matrix/BandStrip.js:65`, `matrixspec.js:78-84`.
- D-09 (Behaviors to test): the plan names behaviors and the test writer picks unit, lane and assertion. Each holds one result: a section of any IIR type carrying `p=l` or `p=m` is not marked bad; a section carrying any other `p` value is marked bad; editing another argument in the stage editor keeps `p`; switching the section's type keeps `p`; an EQ Assistant amend keeps `p`; the `p` control sets, changes and clears `p`. Sections without `p` stay pinned by existing tests, with no new tests for them. Evidence: `CLAUDE.md` ("A plan names the behavior, not the test"), `docs/testing.md` rules 9, 11, 12, 15 and 17.
- D-10 (Test discipline): tests are written first with a red run against the pre-change code; existing tests are never edited to pass; if the `p` control changes what an existing test pins (for example `tests/js/components/matrix/matrixstageeditor.test.js:72-75`, 5 inputs for `peak`), the plan goes back to the owner. Issue text and the select's option labels are copy and are never asserted. Evidence: `docs/testing.md` rules 8 and 9. Owner ruling at `/cad-plan`, 2026-12-08: tests that pin how many controls render are defects under `docs/testing.md` rule 11, never bumped; they are reshaped into the behavior they serve or deleted (rules 11 and 12). Scope, one cause (`~/dev/CLAUDE.md` 10.2): the four `argCount(...)` pins in `tests/js/components/matrix/matrixstageeditor.test.js`, and the exact `controls` and `values` counts `wheelOverEverything` checks in `tests/js/components/chrome/wheelbinding.test.js`, whose non-vacuity job (rule 10) is kept.

## Acceptance criteria

- [ ] AC1: In the stage editor, a section of any IIR type, biquad included, carrying `p=l` or `p=m` shows no issue, and its chip is not marked `bad`.
- [ ] AC2: A section carrying `p` with any other value (for example `p=L` or `p=x`) shows an issue, and its chip is marked `bad`.
- [ ] AC3: After another argument of a `p=l` or `p=m` section is edited in the stage editor, its text still carries the same `p` value.
- [ ] AC4: After a `p=l` or `p=m` section's type is switched in the stage editor, or the section is amended through the EQ Assistant, its text still carries the same `p` value.
- [ ] AC5: The stage editor's `p` select writes `p=l` or `p=m` into the section text, and `none` removes `p`.
- [ ] AC6: hqptuner's eqlab submodule pointer names an eqlab `master` commit that carries the fix, the existing tests pass unedited except the count pins D-10's owner ruling reshapes or deletes, and `make check` is green.
- [ ] AC7: `CHANGELOG.md` `[Unreleased]` holds the owner's line for this phase verbatim under `### Added`, `- **Parametric EQ stages can now be linear or minimum phase.**`, and no other line for it.

## Flagged assumptions

- HQPlayer honors `p` on `biquad` sections; the manual's "each parametric IIR plugin section" is read as every section of the plugin - Likely; if wrong: a `biquad;p=l` passes the editor while HQPlayer ignores or rejects it.
- Whether `p` has any effect when `iir2fir` is 0 or 1 is undocumented; this phase does not depend on it - Unclear; if wrong: none for this phase.
- The eqlab push (D-01) precedes any hqptuner ship; CI, the docker build and the release check out the submodule commit - Confident; if wrong: those jobs fail to fetch the pinned commit.
