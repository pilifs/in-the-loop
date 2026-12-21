# Challenge a single saved question on its original evidence

Turn a replayed answer into an editable question, compare an alternative on the same checked view, and see when a description changed without changing the calculation.

- [catalog.rs](../../../../engine/cli/src/catalog.rs)
- [itl_catalog.py](../../../../engine/python/itl_catalog.py)
- [itl_questions.py](../../../../engine/python/itl_questions.py)
- [test_catalog.py](../../../../engine/python/test_catalog.py)
- [test_questions.py](../../../../engine/python/test_questions.py)
- [getintheloop-questions-north-star-results.md](../../../../llm-dlc/loops/getintheloop-questions-north-star-results.md)

```json
{
  "brief": "getintheloop-questions-north-star",
  "evidence": {
    "engine/cli/src/catalog.rs": "6ed183ea317172a883af6d9e74effbb68ac7e12efe3e2e5b63958c534e37e160",
    "engine/python/itl_catalog.py": "1ea15dbe0eabca519c83a909708ddb569aca9becd3751f226adcb8b70c28a9a1",
    "engine/python/itl_questions.py": "b7f4ef0afd0b6a0a2b27a0dc8266c97d2eda0717fdd00050343ebb864bb2209a",
    "engine/python/test_catalog.py": "0318b92cc9720056e905c4ab49f9e18afdb45fc88f7b4a9172d95a6bd649b70c",
    "engine/python/test_questions.py": "866487c4d58c9f2c41dd4fdf7855eff0827208320edf3b47b0d84dd08aa65574",
    "llm-dlc/loops/getintheloop-questions-north-star-results.md": "53fc4fe7eb2fd6b94edaf3a36441f7306a7d7ee36c404501d1e0d88570f1ca0e"
  },
  "id": "itl-question-challenge",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "Turn a replayed answer into an editable question, compare an alternative on the same checked view, and see when a description changed without changing the calculation.",
  "title": "Challenge a single saved question on its original evidence"
}
```
