# Compare open regression records with one saved test run

A maintainer can see which exact guards ran on a revision alongside each record’s current gap, owner and confirmation condition. A stale selector leaves independent results visible. The report changes no records.

- [tests.py](../../../../factory/commands/tests.py)
- [guard_evidence.py](../../../../lib/tools/guard_evidence.py)
- [test_guard_evidence.py](../../../../lib/tools/test_guard_evidence.py)
- [README.md](../../../../llm-dlc/regressions/README.md)

```json
{
  "evidence": {
    "factory/commands/tests.py": "6299f552d9ebd275232f9e2cc56458a221b2d42bfeceedd6ab0377eb59379e88",
    "lib/tools/guard_evidence.py": "c6ae628bd391b9a69039939264a7d7938bbc6f5289f384474856bb6094405364",
    "lib/tools/test_guard_evidence.py": "4ebc0012523d47bb423744e0746a1e4aaa9abac6931553142fcd94f1776809ac",
    "llm-dlc/regressions/README.md": "7defcfbcf03d086b87d1807a56ef15e0a8a746869a295f1a4ba6c131bd846cb4"
  },
  "id": "guard-receipts",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "A maintainer can see which exact guards ran on a revision alongside each record’s current gap, owner and confirmation condition. A stale selector leaves independent results visible. The report changes no records.",
  "title": "Compare open regression records with one saved test run"
}
```
