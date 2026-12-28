# Task: rate-dial-hatched-tier-pick

## What shipped

- A hatched rate tier cannot be selected: pickTier refuses a landing on an unavailable tier (tap, drag, keys), on the Output drawer dial and the Station Builder Rates dial. Spec rule added to faceplate.md's Rate dial line. Tests reshaped under testing.md rules 12 and 15 with a seam-clamp test.

## Commits

| Task | Commit | Description |
| --- | --- | --- |
| 1 | 04be5e6b275558ea43fb1130ac4d3188705129c1 | fix(rate-dial): a hatched rate tier cannot be selected |
| 1 | 17effe7a79471ae86a89e47192e88f02c450a389 | test(rate-dial): keep one hatched-tier test per dial and pin the landed tier |
| 1 | 80e142c4973b4ec0a1207088261cb1ae8915946e | docs: task plan rate-dial-hatched-tier-pick |

## Files

### Task 1: rate-dial-hatched-tier-pick

- **Files:** .planning/tasks/rate-dial-hatched-tier-pick/PLAN.md, .planning/tasks/rate-dial-hatched-tier-pick/reports/plan-1.md, docs/spec/faceplate.md, hqptuner/static/store/faceplate/drawers/output.js, tests/js/components/faceplate-drawers-output/drawers-output-dial-source.test.js, tests/js/store/faceplate/drawers-output.test.js
