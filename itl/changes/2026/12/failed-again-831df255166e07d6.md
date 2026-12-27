# Keep retry evidence with the failed method and check run duration

In invented receipts before this change, a sibling crash obscured a first pass, a retry of a different case hid the first error and a missing duration implied a later run. The same controls now preserve the pass, flag the retry conflict and leave chronology uncertain. A measured zero still establishes order.

- [failed_again.py](../../../../lib/tools/failed_again.py)
- [test_failed_again.py](../../../../lib/tools/test_failed_again.py)
- [Previous change](../../2026/12/failed-again-c00f5e9d1d240fd9.md)

```json
{
  "evidence": {
    "lib/tools/failed_again.py": "4a289ff6fe47019410cc16844b52c25207e72eed4fd3a0e2eab85b5a5e3933cd",
    "lib/tools/test_failed_again.py": "5d80cf392f152e492f8ba32297bc88ba8ae6c4f69eff17ba1f5280ca4ee3d82e"
  },
  "id": "failed-again",
  "kind": "correction",
  "previous": "itl/changes/2026/12/failed-again-c00f5e9d1d240fd9.md",
  "schema": "itl-change/v1",
  "scope": "In invented receipts before this change, a sibling crash obscured a first pass, a retry of a different case hid the first error and a missing duration implied a later run. The same controls now preserve the pass, flag the retry conflict and leave chronology uncertain. A measured zero still establishes order.",
  "title": "Keep retry evidence with the failed method and check run duration"
}
```
