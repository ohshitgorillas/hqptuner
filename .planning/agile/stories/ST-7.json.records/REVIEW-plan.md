{ "findings": [
  { "file": ".planning/agile/stories/ST-7.json",
    "line": 5,
    "severity": "medium",
    "claim": "Acceptance lines 1 and 2 cannot pass as written, and no task makes them pass: `node --test tests/js/components/tabs/outputtab.test.js` has no vendor loader, and the plan only records this in its Notes while its tasks verify with a different command.",
    "failure_scenario": "Anyone checking the finished story with the literal acceptance command gets `ERR_MODULE_NOT_FOUND: Cannot find package 'htm' imported from hqptuner/static/lib/dom.js` and no test runs (seen on the current tree). The Makefile's test-js target passes `--import ./tests/js/support/vendor-resolve.js`. The acceptance text needs that flag, or the plan must state that the check runs with it in NODE_OPTIONS." },
  { "file": "hqptuner/conf/mac/macform.py",
    "line": 150,
    "severity": "medium",
    "claim": "Task 5 says a preset without a `<coreaudio>` element adds none of the CoreAudio fields to the preview, but loading that preset on a Mac switches DoP and 48k DSD off, so the new section would show the running values where Apply writes off.",
    "failure_scenario": "The Mac runs with coreaudio_dop on. The user picks a stored preset with backend `combo` and no `<coreaudio>` element, for example one saved from a Linux daemon. The preview has no `coreaudio_dop`, so `previewedValue` in store/resolve.js returns null and the open CoreAudio section shows DoP on from the running form. On Apply, `whole_config` starts every known checkbox at \"0\", so the /config post leaves the box out and DoP goes off. Checked by calling `whole_config` on the captured XML with `<coreaudio>` removed: it gives coreaudio_dop=0 and coreaudio_anydsd=0. The schema already has `absentOff` for this case (`sdm_nocleanup` in store/schema/dsp.js); the plan uses neither that nor a \"0\" in the preview." }
] }
