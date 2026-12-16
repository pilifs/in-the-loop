# Reuse the checked inputs of a source review within one verification

A repair keeps its original verified declaration and baseline in memory. Each candidate still needs its own answers. Checking two drafts took a median 774 ms on the reference history.

- [getintheloop-north-star-results.md](../../../../llm-dlc/loops/getintheloop-north-star-results.md)
- [proposal.py](../../../../llm-dlc/tools/loop_review/proposal.py)
- [repair.py](../../../../llm-dlc/tools/loop_review/repair.py)

```json
{
  "brief": "getintheloop-north-star",
  "evidence": {
    "llm-dlc/loops/getintheloop-north-star-results.md": "c0f0c4f8779cd878b9bb7f34004584ae87a572d4e27361db326a645542225c8b",
    "llm-dlc/tools/loop_review/proposal.py": "a19146d2a3e90def3b6f8e8193ccd537f80991da560a00bd619f0ee956d4d978",
    "llm-dlc/tools/loop_review/repair.py": "798248f3a640f57809883fdba7893322574c2c5bb45f692d88671869719979cd"
  },
  "id": "reuse-reviewed-runner-inputs",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "A repair keeps its original verified declaration and baseline in memory. Each candidate still needs its own answers. Checking two drafts took a median 774 ms on the reference history.",
  "title": "Reuse the checked inputs of a source review within one verification"
}
```
