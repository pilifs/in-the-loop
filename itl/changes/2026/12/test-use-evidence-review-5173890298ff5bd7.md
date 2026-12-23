# Distinguish missing paths, file types and executable Python inputs

The test comparison handles executable scripts without treating their mode as part of a Git object ID. The recorder notices retargeted links and leaves a case unrecorded when a custom path conversion could have side effects.

- [case_selection.py](../../../../lib/tools/case_selection.py)
- [test_case_selection.py](../../../../lib/tools/test_case_selection.py)
- [sitecustomize.py](../../../../lib/tools/test_uses/sitecustomize.py)
- [Previous change](../../2026/12/test-use-evidence-review-455feb024a0198a6.md)

```json
{
  "evidence": {
    "lib/tools/case_selection.py": "525c16bc34c47c2db7df6afe79959a2eaf02441d868d2486024d558207b05cf2",
    "lib/tools/test_case_selection.py": "1de4c70681b028abd8b978d6003ccd0af7bdb5d78ef8813d2774c08389cc0355",
    "lib/tools/test_uses/sitecustomize.py": "aa8b487f60cc8440064c89e561587a16a33abbd716c166f056ce325e773a4f81"
  },
  "id": "test-use-evidence-review",
  "kind": "correction",
  "previous": "itl/changes/2026/12/test-use-evidence-review-455feb024a0198a6.md",
  "schema": "itl-change/v1",
  "scope": "The test comparison handles executable scripts without treating their mode as part of a Git object ID. The recorder notices retargeted links and leaves a case unrecorded when a custom path conversion could have side effects.",
  "title": "Distinguish missing paths, file types and executable Python inputs"
}
```
