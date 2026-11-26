# Phase 10: Settings show their values and choices - Context

Gathered: 2026-11-25

Feeds: /cad-plan 10

## Scope boundary

In: every list of choices the page reads from HQPlayer's `/config` form is served and shown (Backend, the device entries, Rate conversion, Remodulator structure, PCM rate conversion, idle time, short buffer, FFT size, pipelines, noise filter, the dormant chain's menus, the faceplate's conversion labels, the shaper-fit alert); every number setting HQPlayer's forms carry is served with limits and shown; Output mode shows the mode in force and a pick of it stages nothing; a setting the page shows that the server fails to read is named in `/api/config`; a backend's settings show only when the daemon's form carries that backend; the limit and choice tests read HQPlayer's real 6.0.4 and 6.2.1 forms; `docs/spec/api.md`, `docs/spec/openapi.json` and `docs/spec/faceplate.md:73` are amended to match.

Out: block count and the two CUDA devices, which stay on `/api/engine`; any new user-facing text; any `CHANGELOG.md` entry; graying rows by output mode (`docs/spec/faceplate.md:202`: family-only rows never gray by mode); `matrixConfig`, which `/api/matrix` fills.

Deferred: ASIO and WASAPI rows for a Windows daemon (the drawer builds Network and ALSA only; beyond repairing what is broken). The SVG NaN errors on load noted in `.planning/debug/empty-option-lists.md` (a separate fault).

Plan shape: multiple plans (owner: big, planning splits the work into several plans inside this phase).

## Durable decisions

- D-01 (whole-number step): a number setting whose form gives a min and a max and no step, and whose value is a whole number, steps by 1: `channels`, `alsa_offset`, `alsa_bits`, `alsa_period`, `net_bits`, `net_period`. Hiding a setting without a step, and serving it with no step at all, were the alternatives. Evidence: owner answer 2026-11-25 ("some are 1, others are more granular") and confirmation; live 6.2.1 `/config` form read 2026-11-25 (min and max, no step, on all six); `tests/support/fixtures/config-form-6.0.4.html`; v1 `hqptuner/static/components/controls/index.js:152`.
- D-02 (dB step): the four dB settings step by 0.1: `fixed_volume`, `volume_max`, `volume_min`, `defaults_volume`. 0.5 and 1 were the alternatives. Evidence: owner answer 2026-11-25; `gain_comp` carries step 0.1 on the same form (live 6.2.1 read, `docs/spec/protocol.md:72`).
- D-03 (steepness limits): `post_loudness_lowsteep` and `post_loudness_highsteep` show with the form's step 0.1 and the catalog's 0.1 to 10, since the form gives them no min or max. `docs/spec/faceplate.md:73` ("no client default stands in for one") is amended to allow it. Naming both as unreadable was the alternative. Evidence: owner confirmation 2026-11-25; `hqptuner/static/store/schema/postprocess.js:122-124,173-175`; live 6.2.1 `/matrix` form read 2026-11-25.
- D-06 (backends): a backend's settings show only when the daemon's form carries that backend, ALSA included; one absent from the form is not shown and not named as unreadable. Evidence: owner approval of this wording 2026-11-25; `hqptuner/static/store/ui/backends.js:1-5`; `hqptuner/static/components/faceplate/drawers/output.js:3,26,76,86,100-101`.
- D-07 (unread settings): a setting the page shows that the server fails to read is named in a separate list in `/api/config`, with its reason. A served field keeps meaning "read". No page text is added. Serving such a setting among the fields with empty limits was the alternative. Evidence: owner confirmation 2026-11-25; `hqptuner/core/fieldreadings.py:74-78`.
- D-09 (where choices come from): the choices come from HQPlayer's own form, which `parse_config_form` already reads, and ride with each field's reading. `docs/spec/api.md`, `docs/spec/openapi.json` and the JS `FieldReading` typedef change with it. Lists from `/api/metadata` or `data/*.json`, and a client mirror of the form in the `config` signal, were the alternatives. Evidence: owner confirmation 2026-11-25; `hqptuner/conf/formparse.py:82-102,144-155`; `hqptuner/core/fieldreadings.py:24-34,74-92`; `docs/spec/api.md:16-29`; `hqptuner/static/model/store/reading.js:1-28`; live 6.2.1 form lists 3, 8 and 14 choices for `sdm_conversion`, `integrator` and `pcm_conversion`.
- D-11 (mode domain): the server keeps sending the engine's index for Output mode; the control and every `pcm` or `sdm` comparison on the page read that domain. Serving mode in its form domain, and a client join by name, were the alternatives. Evidence: owner confirmation 2026-11-25; `docs/spec/api.md:31`; `tests/core/test_field_readings.py:45-51`; `docs/spec/settings-truth.md:72`; `hqptuner/static/store/schema/options.js:120-125`; `hqptuner/static/store/schema/gray.js:12`; `hqptuner/static/store/narrow/match.js:186`; `hqptuner/static/store/narrow/devicecaps.js:196`; `hqptuner/static/store/faceplate/drawer/control.js:176`; `hqptuner/static/store/faceplate/builders/snapshot.js:169`.

## Decisions

- D-04 (box limits): a number box takes its min, max and step from the field's served reading, not from the catalog entry. Evidence: `hqptuner/static/components/faceplate/drawer/controls.js:202-215`; `hqptuner/static/store/faceplate/drawer/control.js:170-171`; `docs/spec/faceplate.md:73`.
- D-05 (pinned tests and spec line): `docs/spec/api.md:37` and the two tests that pin "no step means no field" change with the plan the owner approves, never mid-fix. Evidence: `tests/core/test_field_bounds.py:92-101`; `tests/core/test_field_readings.py:160-169`; `docs/spec/testing.md` rule 8.
- D-08 (hardware settings): block count and the two CUDA devices stay on `/api/engine` and are untouched. Evidence: `hqptuner/static/store/faceplate/settings/hardware.js:28-85`; `hqptuner/api/routes/config.py:251-263`.
- D-10 (same cause): every reader of the unfilled `config` signal is fixed, not only the three lists the debug note names. Evidence: `hqptuner/static/store/faceplate/drawer/rows.js:48-49`; `hqptuner/static/store/ui/options.js:139-151`; `hqptuner/static/store/resolve.js:81`; `hqptuner/static/store/schema/dsp.js:12-164`; `hqptuner/static/store/schema/output.js:14,90,99,115,163`; `hqptuner/static/store/faceplate/chain.js:182-190`; `hqptuner/static/store/alerts/shaperfit.js:123`.
- D-12 (mode in force): a pick of the mode already in force stages nothing, and the staging route is fixed with the display. Evidence: `hqptuner/static/store/schema.js:81-86`; `hqptuner/static/store/schema/output.js:76-84`; `hqptuner/api/routes/pending.py:44-65`; `hqptuner/core/pending.py:61-79,90-102`.
- D-13 (real forms in tests): the limit and choice tests read HQPlayer's real forms through `parse_config_form` and `parse_matrix_form`, not hand-made inputs. Evidence: `tests/core/test_field_bounds.py:18-19`; `tests/support/fixtures/config-form-6.0.4.html`; `tests/support/fixtures/matrix-6.0.4.html`.
- D-14 (6.2.1 fixtures): the live 6.2.1 `/config` and `/matrix` forms are captured once, read only, through `HttpConfigClient`, as fixtures beside 6.0.4, as the first step of the plan. Evidence: live read 2026-11-25 (same limits and steps as 6.0.4 on every number setting, same three lists); `hqptuner/conf/httpconf.py:245-256`.
- D-15 (JS seeding): the JS tests for lists and mode seed `readings.value.fields`, not `config.value`. Evidence: 82 files under `tests/js` assign `config.value`; `hqptuner/static/store/signals.js:29`; `tests/js/support/readings.js`.

## Acceptance criteria

- [ ] AC1: With a served `/config` form, the Backend, Rate conversion, Remodulator structure and PCM rate conversion lists each show exactly the choices that form lists for `backend`, `sdm_conversion`, `integrator` and `pcm_conversion`, in the form's order, with the form's current one shown as picked. (ci: e2e)
- [ ] AC2: `GET /api/config` over the committed 6.0.4 and 6.2.1 forms serves a field with limits for every number input on `/config` and `/matrix`: step 1 for `channels`, `alsa_offset`, `alsa_bits`, `alsa_period`, `net_bits`, `net_period`; step 0.1 for `fixed_volume`, `volume_max`, `volume_min`, `defaults_volume`; min 0.1, max 10, step 0.1 for both steepness settings. (ci: check)
- [ ] AC3: Channels switches between Stereo, 5.1, 7.1 and Manual and each switch stages one change; DAC bits shows its value, and a typed value inside the form's 0 to 32 stages one change while 64 does not. (ci: e2e)
- [ ] AC4: With SDM in force, Output mode shows SDM picked; picking SDM leaves nothing to apply; picking PCM stages one change. (ci: e2e)
- [ ] AC5: For every setting the page shows, `/api/config` either serves the field or names it in its unread list with a reason. With a form that carries no ALSA backend, no ALSA row shows and no ALSA setting is in the unread list. (ci: check)
- [ ] AC6: The limit and choice tests parse `tests/support/fixtures/config-form-6.0.4.html`, `matrix-6.0.4.html` and the captured 6.2.1 pair through `parse_config_form` and `parse_matrix_form`, and `scripts/gate.sh make check` prints `exit=0`. (ci: check)
- [ ] AC7: At the hand-back URL against the live daemon, the six controls from the debug note (Channels, Output mode, Rate conversion, Remodulator structure, PCM rate conversion, DAC bits) each show the daemon's current value. (human-verify: needs the live page at the hand-back URL)

## Flagged assumptions

- The catalog carries `grayWhen: isSdm` and `isPcm` on the PCM and SDM rate entries (`hqptuner/static/store/schema/output.js:138,149`) against `docs/spec/faceplate.md:202`; whether the drawer honors them is untraced - Unclear; if wrong: a D-11 fix to the mode comparison turns on a graying the spec forbids.
- Other catalog entries with lane `live` and no `liveKey` (`pcm_filter_1x`, `sdm_modulator` and their siblings) may share the D-12 staging fault when staged from drawer rows; their path is untraced - Unclear; if wrong: the same fault stays on those rows, in scope under `~/dev/CLAUDE.md` 10.2.
- D-12's cause (the pick lands in the live bucket under an empty key and the route answers 422) is read from the code, not seen at runtime - Likely; if wrong: the staging fix aims at the wrong site.
- Whether HQPlayer accepts a fractional value for the four dB settings on restore is undocumented (readme §1.2 says "in dB" only) - Unclear; if wrong: a 0.1 step value is refused or rounded on apply.
- Whether `DevicePicker` has its own device source apart from the `config` signal is untraced - Unclear; if wrong: the device entries need no fix under D-10.
- `volume` draws its limits from `VolumeRange`, which reports min and max and no step (`docs/spec/protocol.md:369`); what step it is served with was not checked - Unclear; if wrong: the live volume setting stays unserved and AC5 names it.
