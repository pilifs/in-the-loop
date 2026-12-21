# Combine and narrow signed review selections offline

Reviewers with partial evidence can check a new selection under the original signed index and identify missing ranges or impossible hidden totals.

- [evidence.rs](../../../../engine/bridge/src/evidence.rs)
- [evidence.rs](../../../../engine/src/evidence.rs)
- [disclosure.rs](../../../../engine/src/evidence/disclosure.rs)
- [event_engine.rs](../../../../lib/tests/event_engine.rs)
- [merkle.py](../../../../llm-dlc/tools/loop_review/merkle.py)
- [selection.py](../../../../llm-dlc/tools/loop_review/selection.py)
- [test_loop_selection.py](../../../../llm-dlc/tools/test_loop_selection.py)

```json
{
  "brief": "getintheloop-north-star-2",
  "evidence": {
    "engine/bridge/src/evidence.rs": "3d60a39eb3d7af858af9320186659148effd8a6c843d8d1207ff42022d157826",
    "engine/src/evidence.rs": "3cbf73b1b62bd38d0bbe731d9eeeafc127e42f38e7343a77735ca47522dc8565",
    "engine/src/evidence/disclosure.rs": "827e1b70ce654531a5974b7cdf966e65e2d1159c393eb1af70639ba7881a23c8",
    "lib/tests/event_engine.rs": "c89cd8e5eeff54b3be967ef342036940ffed656d4c0fc6fbcac1b1d8223f484f",
    "llm-dlc/tools/loop_review/merkle.py": "1a2d44ddbf7d0b14cf3c65c433bdc859bbf011944d6c4cc7cefb878a27f113da",
    "llm-dlc/tools/loop_review/selection.py": "a735b11137e45c05153c41d0239f6393cc76bfdcb14af8db897669bed719c634",
    "llm-dlc/tools/test_loop_selection.py": "a1e2dc99cf2f54d7db968975b2358cea7597b94d470334f5c7a0165e715ecbd5"
  },
  "id": "loop-combine-disclosures",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "Reviewers with partial evidence can check a new selection under the original signed index and identify missing ranges or impossible hidden totals.",
  "title": "Combine and narrow signed review selections offline"
}
```
