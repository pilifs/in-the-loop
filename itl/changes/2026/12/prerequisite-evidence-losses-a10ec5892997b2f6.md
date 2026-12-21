# Show which missing results can hide a policy change

Compare lost results and shared indexes in batches using the same ordered Rust transition as policy cutovers. Keep the original report bound and open the affected decisions without changing the source history.

- [lib.rs](../../../../engine/bridge/src/lib.rs)
- [review_benchmark.py](../../../../engine/review_benchmark.py)
- [precedence.rs](../../../../engine/src/precedence.rs)
- [rollout.rs](../../../../engine/src/precedence/rollout.rs)
- [event_engine.rs](../../../../lib/tests/event_engine.rs)
- [admissions.py](../../../../llm-dlc/tools/loop_review/admissions.py)
- [gates.py](../../../../llm-dlc/tools/loop_review/gates.py)
- [test_loop_gates.py](../../../../llm-dlc/tools/test_loop_gates.py)

```json
{
  "brief": "getintheloop-north-star-2",
  "evidence": {
    "engine/bridge/src/lib.rs": "de792b255a423de036c34b1ce003de244b4758b92c8865c8d2b4870781d4a557",
    "engine/review_benchmark.py": "46303bb0401c590d6c6d3ea3da77af39ebb462b78df6a5c9d9094fb9cab3ed01",
    "engine/src/precedence.rs": "be511788261d95a620ec3a9891098cf89919e4213b2acb33c3404f735457202b",
    "engine/src/precedence/rollout.rs": "f5b1ce45c0ea02d151f58897cb3c9974c55d40d270a3075ec0e7b71d824b30a3",
    "lib/tests/event_engine.rs": "d6c22eb79ae11f499fe55195d6f0546959bf0f1ee90c2c663f1be9495ecbc677",
    "llm-dlc/tools/loop_review/admissions.py": "a5385ba4be342505ee52b316293fe18f72a1a72392ff7c91877e553676a390b3",
    "llm-dlc/tools/loop_review/gates.py": "435c9459664d31fe5f566207609a8f48d6fad6a0b36e9417d332704f4dac06d9",
    "llm-dlc/tools/test_loop_gates.py": "a8d196a37a529157c34500cc62cb10444198f2bb6cc8c3b9d12b035361130e49"
  },
  "id": "prerequisite-evidence-losses",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "Compare lost results and shared indexes in batches using the same ordered Rust transition as policy cutovers. Keep the original report bound and open the affected decisions without changing the source history.",
  "title": "Show which missing results can hide a policy change"
}
```
