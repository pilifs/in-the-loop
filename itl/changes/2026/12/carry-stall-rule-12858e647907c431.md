# Challenge a reviewed stall rule on a later history

Trace newly blocked questions to changes on earlier jobs, added jobs or both. The December 5 rule exposed 194 questions in the December 15 history. Both repairs hold the earlier scope and recover every linked question without inferring a worker outcome.

- [december-5-stalls.json](../../../../llm-dlc/tools/loop_review/examples/december-5-stalls.json)
- [fit.md](../../../../llm-dlc/tools/loop_review/fit.md)
- [stall_transfer.py](../../../../llm-dlc/tools/loop_review/stall_transfer.py)

```json
{
  "brief": "getintheloop-north-star",
  "evidence": {
    "llm-dlc/tools/loop_review/examples/december-5-stalls.json": "64827c7b60919dcf292073c06eff113585b93684c3402bd6d2aac62614a0921b",
    "llm-dlc/tools/loop_review/fit.md": "5d7ce9c1362b7aafcd66e4393ae92f3d14949929e806c1d1bac7ae90e83e074b",
    "llm-dlc/tools/loop_review/stall_transfer.py": "3cdd0ca904e92dd9a656ef1c0092fa502be994e539cab0dcdb57fb48ec056936"
  },
  "id": "carry-stall-rule",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "Trace newly blocked questions to changes on earlier jobs, added jobs or both. The December 5 rule exposed 194 questions in the December 15 history. Both repairs hold the earlier scope and recover every linked question without inferring a worker outcome.",
  "title": "Challenge a reviewed stall rule on a later history"
}
```
