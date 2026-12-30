# Task: coreaudio-sdm-locks-dop

## What shipped

- CoreAudio and WASAPI carry DSD only over DoP, so SDM output with DoP off breaks and falls back to PCM.
- On those backends the SDM mode now grays while the backend's DoP switch is off, with or without a device announcement, and an SDM mode carried in with DoP off is corrected to PCM as a staged edit.
- While the mode is SDM the DoP switch is locked on, captioned "<backend> only supports DSD output over DoP." Leaving SDM frees it.
- ASIO and Auto mode are left alone. The backend list, caption and changelog line are the owner's rulings; HQPlayer's docs are silent on which backends are DoP-only.

## Commits

| Task | Commit | Description |
| --- | --- | --- |
| 1 | fa29bb8837252c17ffd70e12dafcd057dc5276ca | fix(output): lock DoP on while CoreAudio or WASAPI output is in SDM |

## Files

### Task 1: coreaudio-sdm-locks-dop

- **Files:** CHANGELOG.md, docs/architecture.md, hqptuner/static/store/narrow/devicecaps.js, hqptuner/static/store/schema/gray.js, hqptuner/static/store/schema/output.js, tests/js/store/narrow/doponly.test.js, tests/js/support/devicecaps-harness.js
