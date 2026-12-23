# Keep failed and unobserved cases visible in test comparisons

The comparison keeps script callers that can follow different branches, learns from observed passes and checks that a retry ran the failing case successfully. Runtime fixture compilations respect inherited compiler options.

- [test_runtime.py](../../../../examples/tools/targets/test_runtime.py)
- [case_selection.py](../../../../lib/tools/case_selection.py)
- [test_case_selection.py](../../../../lib/tools/test_case_selection.py)
- [test_code_units.py](../../../../lib/tools/test_code_units.py)

```json
{
  "evidence": {
    "examples/tools/targets/test_runtime.py": "c6dfd7b2b61943d304c6ca64d0bdeba2d584c6962178237ef895b5557758a758",
    "lib/tools/case_selection.py": "d392ef44aaef6339de9835590cf40d5dc2b2d6734638856a994fcb11098a93ef",
    "lib/tools/test_case_selection.py": "b058ce98fb5327a17490cbd5d550910f0c57e1ace96785d4fbeb47c7acc713f6",
    "lib/tools/test_code_units.py": "64333857f8eac4236656635a6fffc3264c2473ee321ffd901ce708382f623d79"
  },
  "id": "test-use-evidence-review",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "The comparison keeps script callers that can follow different branches, learns from observed passes and checks that a retry ran the failing case successfully. Runtime fixture compilations respect inherited compiler options.",
  "title": "Keep failed and unobserved cases visible in test comparisons"
}
```
