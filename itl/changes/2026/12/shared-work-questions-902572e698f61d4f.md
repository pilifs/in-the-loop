# Ask several questions about one moment of shared work

One command answers several questions about the same moment of the shared journal and says which moment it was. A list can start with the newest event, take several states or everything a consumer has not done, and leave out what the events say. Events can be found by who acted. Twelve of the hardest questions the factory asks its ledger got the same answers from a journal loaded with the same history.

- [work.rs](../../../../engine/cli/src/work.rs)
- [check_work.py](../../../../engine/python/check_work.py)
- [itl_work.py](../../../../engine/python/itl_work.py)
- [view.rs](../../../../engine/work/src/view.rs)
- [rules.rs](../../../../engine/work/tests/rules.rs)

```json
{
  "evidence": {
    "engine/cli/src/work.rs": "39a79fca4ff9d2137860a18794a2a3c075423eef2feaa04c3faf5604182d0ddc",
    "engine/python/check_work.py": "7b630dc6dc4c5ec999cdd5f25d6fd0103f4b7ab8309e8c34ca52b0cafe9369fc",
    "engine/python/itl_work.py": "f7f9814cccfbc44fe41c75574a2ee29fbfece84a037a9afd435a9016fc5f6956",
    "engine/work/src/view.rs": "496d38c0f66ba65d730f519ef520030f6b735af5c9b8647ee0f269ad8e581b79",
    "engine/work/tests/rules.rs": "208bbddd229ed96119f4ba82ee080a202c55d1023b1f03c8599cd22265e96fbb"
  },
  "id": "shared-work-questions",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "One command answers several questions about the same moment of the shared journal and says which moment it was. A list can start with the newest event, take several states or everything a consumer has not done, and leave out what the events say. Events can be found by who acted. Twelve of the hardest questions the factory asks its ledger got the same answers from a journal loaded with the same history.",
  "title": "Ask several questions about one moment of shared work"
}
```
