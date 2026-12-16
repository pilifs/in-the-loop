# Check the next worker collection for each repaired input

A repair now needs a distinct job reporting the corrected answer to each faulty call before its subsequent runner audit passes. The browser traces each observation to its own receipt.

- [getintheloop-north-star-results.md](../../../../llm-dlc/loops/getintheloop-north-star-results.md)
- [audit_runner.py](../../../../llm-dlc/tools/loop_review/audit_runner.py)
- [repair.md](../../../../llm-dlc/tools/loop_review/repair.md)

```json
{
  "brief": "getintheloop-north-star",
  "evidence": {
    "llm-dlc/loops/getintheloop-north-star-results.md": "7963e3c9ba728df25909410a9ddcad6b0abb3c4d3f0058d0a488c675cd3c772f",
    "llm-dlc/tools/loop_review/audit_runner.py": "de6bc5061334d3e5406a647c39520f57a6d6e6f2d45ed3fc2dc8259278be7f77",
    "llm-dlc/tools/loop_review/repair.md": "1f854ef803b49c47494f129821e68bba2558dbd7260dad3e03a69ccaafb1e3b5"
  },
  "id": "runner-repair-collection",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "A repair now needs a distinct job reporting the corrected answer to each faulty call before its subsequent runner audit passes. The browser traces each observation to its own receipt.",
  "title": "Check the next worker collection for each repaired input"
}
```
