# debug: several v2 settings controls show empty or unselected

Status: open

Slug: empty-option-lists

Attempts: 0

## Symptom

Reported by the owner on the running v2 UI (`http://127.0.0.1:8090`, container built 2026-11-25 11:58):

1. Output Channels cannot be switched from Manual.
2. Output mode shows unselected; selecting it offers an apply that changes nothing.
3. DSD Sources > Rate conversion is empty.
4. Remodulator structure is empty.
5. PCM rate conversion settings are empty.
6. DAC bits is empty.

Fixed means: each control shows its current value and its full list of choices, and a pick stages a real change.

## Hypotheses

- [x] Select settings get no option list because the client reads options from a `config` signal nothing fills, and the server no longer serves options - confirmed - symptoms 3, 4, 5
- [x] Number settings vanish from `/api/config` because their limits are judged incomplete when the daemon's form gives no `step` - confirmed against the 6.0.4 form fixture, not yet against the live 6.2.1 form - symptoms 1, 6
- [x] Output mode is served as the engine's index (`"2"`) while the control's choices are `pcm` / `sdm` / `auto` - confirmed from the payload and the schema; `fieldOf` not traced - symptom 2
- [ ] A render error in one drawer leaves its controls empty - untested, no longer needed for the six symptoms - the SVG NaN errors on load are a separate fault
- [x] The running container is stale against the tree - refuted - see Observations

## Observations

- `GET /api/health` -> `phase: Ready, credentials_ok: true` -> the app is connected to the daemon.
- `GET /api/config` -> 78 fields; `mode` engine `{value: "2", name: "SDM (DSD)"}`, file `{value: "sdm"}`; `sdm_conversion` file `"2"`, `integrator` file `"7"`, `pcm_conversion` file `"12"`, engine `null` on all three; no field named for channels -> current values reach the client; the mode value has three spellings (index `"2"`, enum value `"1"`, file `"sdm"`).
- `GET /api/enumerations` -> `modes` `[source] -1, PCM 0, SDM (DSD) 1`, `mode {index: "2"}`; lists only modes, filters, shapers, rates, junk_filters -> no option list for the three conversion settings comes from here.
- `GET /api/metadata` -> `settings/dsp/sdm_integrator` and `sdm_conversion` carry `options`; `plain_names` has `sdm_conversion`, `sdm_integrator`, `pcm_conversion` -> option data exists server-side; note the config field is `integrator` and the metadata key is `sdm_integrator`.
- `/srv/hqptuner/rebuild/result` -> build finished 11:58:22, `status=0`; last commit under `hqptuner/` is 11:58:47 -> the container matches the tree, stale build ruled out.
- `scripts/snap.py --console` on the home page -> repeated `<path> attribute d: Expected number, "M28 NaN L29.9 NaN…"`, `<text> attribute y: "NaN"`, `<circle> attribute cx: "-Infinity"` -> some SVG plot is fed NaN on load; not yet tied to the five controls.
- `grep 'config.value ='` over `hqptuner/static` (tests aside) -> no hit; `store/resolve.js:81` `configByName = byName(config.value?.fields)`; `store/ui/options.js:139` `optionsFor("config", field)` reads `configByName[field].options` -> every `optionsFrom: "config"` dropdown (`sdm_conversion`, `integrator`, `pcm_conversion`, `store/schema/dsp.js`) gets `[]`.
- `core/fieldreadings.py:70` `_field` builds `FieldReading` with engine, file, staged, lane, show, restarts, diverges, bounds and no options; `parse_config_form` on `tests/support/fixtures/config-form-6.0.4.html` yields 3, 8 and 14 options for the three selects -> the options are read from the daemon and dropped before the API.
- `query.readable()` has 93 rows, `/api/config` served 78; the 22 missing all carry a `BoundsSelector` (`channels`, `alsa_bits`, `net_bits`, `volume_max`, `volume_min`, `defaults_volume`, the `*_period` and `*_offset` rows, `fixed_volume`, `volume`, two loudness steepness rows, `nblocks`, `cuda_dev`, `cuda_cdev`) -> `_field` returns `None` when `bounds_of` is `None` (`core/fieldreadings.py:73`), dropping the whole field.
- Fixture form: `channels {min: 2, max: 32}`, `alsa_bits {min: 0, max: 32}`, no `step` on any number input; `core/fieldvalues.py:97` returns `None` unless min, max and step are all present -> no limits, so no field. `tests/core/test_field_bounds.py:19` feeds a made-up input with `step="2"`, so the suite never meets a form without one.
- `store/schema/options.js:121` `MODES` values `pcm` / `sdm` / `auto`; served `mode` has `show: "engine"`, engine value `"2"` -> no choice matches, and a pick of `sdm` stages a value equal in meaning to the running one.
- Not explained by the above: `nblocks`, `cuda_dev`, `cuda_cdev` have `BoundsSelector(source=None)` and can never be served as written; `volume` draws on `volume_range`, not checked.

## Resolution

