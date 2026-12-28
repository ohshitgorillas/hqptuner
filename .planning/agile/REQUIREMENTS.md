# Requirements

- **BUG-01**: User can save a snapshot to one station without it disappearing from another station.
- **BUG-02**: User is offered only modulators the running output rate supports, and a live apply that stops playback reports the stop instead of ok.
- **BUG-03**: User sees the HF filter lamp lit only for content the filter acts on.
- **BUG-04**: User can apply PCM filters while in SDM output mode without the engine resetting.
- **BUG-05**: User sees the app dimmed while HQPlayer is unavailable or disconnected.
- **FILT-01**: User finds an entry for each new "aclean" filter in the shipped filter data, ported from v1 with its description and simplified name.
- **SPEC-02**: User sees the whole trace under the Trace spectrum style, its line and fill without the falling shadow under Fade, and no trace under the other styles (Bars, Ridges, Aurora, Flames), whatever the color suite.
- **SPEC-01**: User can switch the spectrum between sum, left and right.
- **TEST-01**: Owner can find each behavior on `todo.txt`'s triaged "untested behaviors" list covered by a test, or struck from the list.
- **STAT-01**: User can build a station from scratch through the Station Builder's Overview and nine steps, backed by NAA bring-up, IPv6 detection, USB listing and Connection checks that each run when tapped, restore what they change and verify by readback.
- **STAT-02**: User can delete a preset from the Station builder.
- **HOLD-01**: User can tell which staged changes Discard drops.
- **PKG-01**: User who clicks "Open HQPTuner" in a packaged build gets the app in a window of its own that does not look like a browser and shows nothing but HQPTuner; the app can still be opened in any browser.
- **CUT-01**: User gets the v2 faceplate as the only entry, with the v1 components, CSS, LIVE and METER modes and their tests deleted, `README.md` and `CONTRIBUTING.md` rewritten where they describe the v1 shell, and release 2.0.0.
- **HF-01**: User gets HF filter recommendations only; the HF auto-pilot no longer engages a filter.
- **HOLD-02**: User sees apodizing warnings only above a rate of events that fits listening sessions.
- **HOLD-03**: User can use the Space/Emphasis toggle for hi-res content on the Perfect Ten and Lifelike presets.

## Highest IDs carried from the old path

- BUG-05
- FILT-01
- SPEC-02
- TEST-01
- STAT-02
- HOLD-03
- PKG-01
- CUT-01
- INTG-05
- METER-01
- HF-01
