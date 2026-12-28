# Identify a recovered Python method in a failed shared retry

Guard and named lookups now recognize a recovery when complete attempts show that another method explains the failed retry. Neither the recovered method nor its siblings gain a clean pass.

- [guard_evidence.py](../../../../lib/tools/guard_evidence.py)
- [named_tests.py](../../../../lib/tools/named_tests.py)
- [test_named_tests.py](../../../../lib/tools/test_named_tests.py)
- [python-retry-evidence-results.md](../../../../llm-dlc/loops/python-retry-evidence-results.md)

```json
{
  "evidence": {
    "lib/tools/guard_evidence.py": "01d4b254fdd08164ed4667196b9f75e8334bdeb370577c5a8a64ba8d85917e43",
    "lib/tools/named_tests.py": "f743ad525f726aad62f14e0fea7d047b89b628446f853209924725f62195bab8",
    "lib/tools/test_named_tests.py": "b8cee469b73447c7c06bfe98db5c13d0c50db96d6f51f143272fd538b8264989",
    "llm-dlc/loops/python-retry-evidence-results.md": "8ddf29707e996bc1c96610894c78b02dd11d817884d5b58e04bd14e09b37e4f5"
  },
  "id": "python-mixed-retry",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "Guard and named lookups now recognize a recovery when complete attempts show that another method explains the failed retry. Neither the recovered method nor its siblings gain a clean pass.",
  "title": "Identify a recovered Python method in a failed shared retry"
}
```
