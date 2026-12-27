# Report an unusable receipt even when no guard is linked

Review found that a record without guards could hide a problem with the saved run. The comparison checks the receipt and tree once for the entire request and explains any failure above the records.

- [tests.py](../../../../factory/commands/tests.py)
- [guard_evidence.py](../../../../lib/tools/guard_evidence.py)
- [test_guard_evidence.py](../../../../lib/tools/test_guard_evidence.py)
- [README.md](../../../../llm-dlc/regressions/README.md)
- [Previous change](../../2026/12/guard-receipts-ce9caf6aa91dc39f.md)

```json
{
  "evidence": {
    "factory/commands/tests.py": "fe99f7b3f99ba6056b0153214d2537589b71988300e8742aacf6af7aaf6aabcd",
    "lib/tools/guard_evidence.py": "d4492fb4f2899cb53c2023beeefb109e92f26e2ee8c8dc84f8d964d1e3a536b0",
    "lib/tools/test_guard_evidence.py": "16bc6f3956d6c7511bfdbf3b782d5f9867789d2a61988d0ca880bec22916a0e7",
    "llm-dlc/regressions/README.md": "9f4e45066729e737356482c7c3ff6e94272f8337e1ed550e1f86184baf6a99a8"
  },
  "id": "guard-receipts",
  "kind": "correction",
  "previous": "itl/changes/2026/12/guard-receipts-ce9caf6aa91dc39f.md",
  "schema": "itl-change/v1",
  "scope": "Review found that a record without guards could hide a problem with the saved run. The comparison checks the receipt and tree once for the entire request and explains any failure above the records.",
  "title": "Report an unusable receipt even when no guard is linked"
}
```
