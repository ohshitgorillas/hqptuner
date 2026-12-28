{ "findings": [
{ "file": ".planning/phases/6/PLAN-2.md",
"line": 160,
"severity": "medium",
"claim": "The plan knowingly ships a path where the blank Max pre-ringing control writes ringlimit=\"\" to HQPlayer's config, contradicting D-04 (blank means absent; HQPTuner writes none until the user sets a value), and defers it to the owner instead of planning the fix.",
"failure_scenario": "Config has no ringlimit, so the control is blank (baseline undefined). User types 2, then clears the box. NumberBox onChange stages \"\"; resolve.js isDirty compares String(\"\") !== String(undefined) ('undefined'), so the entry stays dirty and is not dropped. Apply routes matrix_ringlimit through edit_element/set_attr and writes <matrix ... ringlimit=\"\">. HQPlayer then reads an empty ringlimit, which is undocumented and may parse as 0, a non-negative limit that changes which EQ sections go linear phase. The same path means a user can never return a set ringlimit to absent. The control reads blank again, so the user sees nothing wrong."
},
{ "file": ".planning/phases/6/PLAN-2.md",
"line": 133,
"severity": "medium",
"claim": "Plans 1 and 2 edit two existing test files (tests/js/store/tabmap.test.js MATRIX_KEYS and tests/live/test_live_forms.py MATRIX_GLOBALS), so AC6 ('make check is green, with existing tests unedited') and D-11 ('existing tests are never edited') fail as written; the plans only raise this with the owner after execution.",
"failure_scenario": "Plan 2 Task 2 adds \"matrix_ringlimit\" to MATRIX_KEYS, because the tabmap sweep (tabmap.test.js:209 deepEqual) goes red on any new Matrix key. Plan 1 Task 3 (PLAN-1.md:67) adds \"ringlimit\" to MATRIX_GLOBALS and rewrites its comment, because CATALOG_FIELDS is derived from FIELD_MAP. Both edits are committed before the owner sees them. At verification AC6's 'existing tests unedited' is false, with no owner ruling recorded beforehand. The CONTEXT does not reconcile AC6 with D-03 adding a Matrix control."
}
] }
