# Phase 6: IIR to FIR ringing limit survives - Context

Gathered: 2026-12-09

Feeds: /cad-plan 6

## Scope boundary

In: HQPlayer 6.3's `ringlimit` attribute on `<matrix>` (readme §1.11, manual §7 p. 46): a "Max pre-ringing" control in the matrix General card that reads it from HQPlayer's config and writes it, the manual's text as its tooltip, the fake daemon learning the attribute, proof that every HQPTuner write touching `<matrix>` keeps it, and the owner's changelog line.

Out: saved `<matrix_profile>` elements, which HQPTuner keeps writing with only `name`; a version gate, since the attribute does nothing on an engine older than 6.3; preset behavior, which already carries the stored config whole; the per-section `p` argument and its control from phase 5, which stay as they are.

Deferred: None.

Plan shape: multiple plans (owner: "Big", planning splits the work inside this phase).

Roadmap drift: ROADMAP.md Phase 6 success criterion 2 ("On HQPlayer 6.2, matrix writes behave as today") is dropped by D-01, and its "Unknown before planning" line is settled by D-02; `/cad-phase edit 6` brings the roadmap in line. REQUIREMENTS.md holds no row for this phase.

## Durable decisions

- D-01 (Shown, no version gate): HQPTuner shows the ringing limit as a control on every HQPlayer release, with no 6.2 versus 6.3 gate, because on an engine older than 6.3 the attribute does nothing (owner, 2026-12-09). Rejected: carrying it without a control, and gating the control on the release from `/about` or on the daemon's `/matrix` page. Evidence: owner answers 2026-12-09, `hqptuner/engine/release.py`.

## Decisions

- D-02 (Attribute): the setting is `ringlimit` on the live `<matrix>` element, beside `enabled`, `engine`, `expand_hf` and `iir2fir`. HQPlayer 6.3's own form field is `<input type="number" id="ringlimit" name="ringlimit" min="-1" max="1000" step="0.001">` labeled "Max pre-ringing", with no unit. Evidence: `docs/official/hqplayerd-readme.txt:826-829`, `strings /usr/bin/hqplayerd` (hqplayerd 6.3.1-9), manual §7 p. 46.
- D-03 (Control): a new `FIELD_MAP` entry `matrix_ringlimit` maps to (`matrix`, `ringlimit`); the control sits in the matrix General card after `matrix_iir2fir`, labeled "Max pre-ringing", a number from -1 to 1000 in steps of 0.001, with no unit, editable whatever IIR to FIR is set to. Evidence: `hqptuner/conf/presetconf.py:142-147`, `:385-421`, `hqptuner/static/components/matrix/Tab.js:48`, `hqptuner/static/store/schema/postprocess.js:286-296`, `hqptuner/data/settings.json:199-208`, `docs/matrix-spec.md:92`.
- D-04 (Absent value): with no `ringlimit` in the config the control is blank, and HQPTuner writes none until the user sets a value. Clearing the control removes `ringlimit` from `<matrix>`; HQPTuner never writes `ringlimit=""`. Evidence: 0 occurrences across `/srv/hqptuner/state/presets/{Headphones,Office,Speakers}.xml` and no `<matrix>` in `/etc/hqplayer/hqplayerd.xml.rpmnew` (2026-12-09).
- D-05 (Tooltip): the control's tooltip is the manual's text, verbatim (owner, 2026-12-09: "whatever the fucking manual says"): "When linear phase conversion is requested, it is also possible to define which parametric EQ sections are converted to linear phase, and which ones are left minimum phase. This can be done either by specifying maximum allowed amount of pre-ringing in time (negative value disables this), or within description of each parametric section. The ringing time setting overrides possible value set in the parametric sections." Evidence: manual §7 p. 46.
- D-06 (Survival): every HQPTuner write that touches `<matrix>` keeps `ringlimit`: settings writes edit one attribute in place through `set_attr`, the pipeline, post-process and profile-materialize writes edit only the `<matrix>` body, and no path POSTs the daemon's `/matrix` form. Tests prove each path. Evidence: `hqptuner/conf/xmledit.py:215-234`, `:338-352`, `:367-374`, `hqptuner/conf/matrixconf.py:125-176`, `hqptuner/conf/matrixscope.py:45-80`, `hqptuner/conf/httpconf.py:275-277`, `:331-355`, `hqptuner/lanes/http/engineattrs.py:79-89`.
- D-07 (Fake daemon): the fake daemon's restore adopts `ringlimit` and its backup renders it only when set, so a survival test goes red for the right reason; its 6.0.x baseline otherwise stays. Evidence: `tests/support/fake_config_xml.py:40`, `:91-92`, `:135-146`, `tests/support/fake_http.py:30`, `:345`, `:667`.
- D-08 (Presets): preset save stores the config verbatim and preset load restores it whole, so a loaded preset brings back its own `ringlimit` or none; preset behavior is unchanged. Evidence: `hqptuner/presets/presetlane.py:139-158`, `:252-300`, `hqptuner/conf/presetzip.py:106-112`.
- D-09 (Profiles): saved `<matrix_profile>` elements are out of scope; overwrite-save and materialize keep their behavior. Evidence: `hqptuner/conf/matrixprofiles.py:83-128`, `hqptuner/conf/matrixconf.py:139-159`, `docs/official/hqplayerd-readme.txt:951-953`.
- D-10 (Changelog): the only entry, under `[Unreleased]` `### Added`, verbatim: `- **The maximum pre-ringing of linear phase IIR to FIR conversion can now be set.**` Evidence: `CHANGELOG.md:5-10`; owner answer 2026-12-09.
- D-11 (Tests): new behavior is written tests-first with a red run against the pre-change code; existing tests are never edited to pass, except that the new control's name is added to the Matrix control list `MATRIX_KEYS` in `tests/js/store/tabmap.test.js` and to `MATRIX_GLOBALS` in `tests/live/test_live_forms.py` (owner, 2026-12-09); the plan names behaviors and the test writer picks unit, lane and assertion; tooltip text is copy and is never asserted. Evidence: `CLAUDE.md`, `docs/testing.md` rules 8, 9, 15 and 17.
- D-12 (Spec): `docs/matrix-spec.md` gains a `ringlimit` row in its `<matrix>` attribute table, from D-02's facts. Evidence: owner, 2026-12-09.

## Acceptance criteria

- [ ] AC1: With `<matrix ringlimit="X">` in HQPlayer's config, the matrix General card's "Max pre-ringing" control shows X. With no `ringlimit` there, the control is blank.
- [ ] AC2: Entering a value from -1 to 1000 in the control and applying it writes `ringlimit` with that value on `<matrix>` in HQPlayer's config.
- [ ] AC3: With `ringlimit` set, every HQPTuner write that touches `<matrix>` leaves `ringlimit` at the same value. That covers changing another matrix setting, editing a pipeline, editing post-processing, and switching or materializing a matrix profile.
- [ ] AC4: With no `ringlimit` in the config, those same writes add none.
- [ ] AC5: The control's tooltip is the D-05 manual §7 p. 46 text, verbatim.
- [ ] AC6: `CHANGELOG.md` `[Unreleased]` `### Added` holds `- **The maximum pre-ringing of linear phase IIR to FIR conversion can now be set.**` and no other line for this phase. `make check` is green, with existing tests unedited except the two control-list additions D-11 names.
- [ ] AC7: Clearing a set "Max pre-ringing" control and applying removes `ringlimit` from `<matrix>`; no `ringlimit=""` is ever written.
- [ ] AC8: `docs/matrix-spec.md` documents `ringlimit`.

## Flagged assumptions

- HQPlayer writes no default `ringlimit` when the user never sets one - Likely; if wrong: the control shows HQPlayer's default instead of blank.
- The unit of `ringlimit` is undocumented ("in time"); HQPTuner shows none, as HQPlayer's own field does - Unclear; if wrong: none for this phase.
- Whether HQPlayer 6.3 writes `ringlimit` on saved `<matrix_profile>` elements, and whether a `MatrixSetProfile` switch applies it, is undocumented - Unclear; if wrong: an HQPTuner overwrite-save drops a profile's ringing limit.
- Editable whatever IIR to FIR is set to, as HQPlayer's own field is - Likely; if wrong: the value takes effect only with linear-phase conversion, with nothing in the control saying so.