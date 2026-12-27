# Check filtered Python retry commands and recovery lists

The guard reader accepts the matching method filters used by the proof and timing profiles and withholds recovery when the recovered-target list is malformed.

- [guard_evidence.py](../../../../lib/tools/guard_evidence.py)
- [test_named_tests.py](../../../../lib/tools/test_named_tests.py)
- [python-retry-evidence-results.md](../../../../llm-dlc/loops/python-retry-evidence-results.md)
- [Previous change](../../2026/12/python-mixed-retry-83510a1a6c1534b6.md)

```json
{
  "evidence": {
    "lib/tools/guard_evidence.py": "a34f53359da3f8dfe66e8b0304411e2310320884d5becd75986010fc048466ac",
    "lib/tools/test_named_tests.py": "13f3791806129eb5c4fe9c4d47b76ea87f49ffe1cb1d266874e1e834d0995560",
    "llm-dlc/loops/python-retry-evidence-results.md": "d15052944e6e59c21808dbd94329de58248fa1796f7d9e31819858c48658b006"
  },
  "id": "python-mixed-retry",
  "kind": "correction",
  "previous": "itl/changes/2026/12/python-mixed-retry-83510a1a6c1534b6.md",
  "schema": "itl-change/v1",
  "scope": "The guard reader accepts the matching method filters used by the proof and timing profiles and withholds recovery when the recovered-target list is malformed.",
  "title": "Check filtered Python retry commands and recovery lists"
}
```
