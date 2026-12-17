# Check live and preview observations on one recorded clock

The Rust rule reconstructs sample requests and terminal decisions from compressed journals. The script checks the original evidence and preserves the distinction between a zero-second string and a raw numeric zero. Signed comparisons reuse canonical bytes within one verification.

- [timeout.rs](../../../../engine/examples/timeout.rs)
- [review_benchmark.py](../../../../engine/review_benchmark.py)
- [history.rs](../../../../engine/src/timeout/history.rs)
- [event_engine.rs](../../../../lib/tests/event_engine.rs)
- [rules.py](../../../../llm-dlc/tools/loop_review/rules.py)
- [test_loop_engine.py](../../../../llm-dlc/tools/test_loop_engine.py)

```json
{
  "brief": "getintheloop-north-star-2",
  "evidence": {
    "engine/examples/timeout.rs": "d4a86f325043b1495e2d06479f7a3b12d123e06050f0d9fe2cf3e9b88c8c27f0",
    "engine/review_benchmark.py": "79c9193b6e9614d3a762aee466d8f7618c6023313a25c5c5a7a6e2cd48fe43b2",
    "engine/src/timeout/history.rs": "bff9f3672327775f3f0c653649ea7d51dadd84fd8538fb23c8d52f004758c72e",
    "lib/tests/event_engine.rs": "55a1b59f3637886ca4f233151cb59af26e57e959538df7e4d1d1ff378e064ef6",
    "llm-dlc/tools/loop_review/rules.py": "5689fa32c00731bbc719d03aebbc6b36ba3f58ba069be8c4ceaf3cfe370f064c",
    "llm-dlc/tools/test_loop_engine.py": "b8e101c05dd2db15411b044c52c6733702a326ff20591062289fa3569849f0c3"
  },
  "id": "engine-time-journals",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "The Rust rule reconstructs sample requests and terminal decisions from compressed journals. The script checks the original evidence and preserves the distinction between a zero-second string and a raw numeric zero. Signed comparisons reuse canonical bytes within one verification.",
  "title": "Check live and preview observations on one recorded clock"
}
```
