# Show which replies each independent prompt change would invalidate

Connect signed local turns on the Rust graph, audit the lost replies by indexed replay and let a reviewer follow each affected turn in the offline page.

- [review_benchmark.py](../../../../engine/review_benchmark.py)
- [dependencies.rs](../../../../engine/src/dependencies.rs)
- [survey.rs](../../../../engine/src/turns/survey.rs)
- [event_engine.rs](../../../../lib/tests/event_engine.rs)
- [getintheloop-north-star-2-results.md](../../../../llm-dlc/loops/getintheloop-north-star-2-results.md)
- [turn_page.py](../../../../llm-dlc/tools/loop_review/turn_page.py)
- [turns.py](../../../../llm-dlc/tools/loop_review/turns.py)
- [test_loop_engine.py](../../../../llm-dlc/tools/test_loop_engine.py)

```json
{
  "brief": "getintheloop-north-star-2",
  "evidence": {
    "engine/review_benchmark.py": "8cf30b49902e9151a08b092dbe69d043dd5c00ee2aa856ab048f0048f26d11fc",
    "engine/src/dependencies.rs": "8185790cfcd16fafb8929f8fc508091b9f5574ba4388378bb11b9e6df3a3ac0a",
    "engine/src/turns/survey.rs": "6f02ee414da21b59328dfeb53784e7921f7561b25500101ae8a0c2e1efbd3d41",
    "lib/tests/event_engine.rs": "f659a16168c6a9260c3e1028b24d39dc922d62a0cc6461bf7c2cd1bb40746fc9",
    "llm-dlc/loops/getintheloop-north-star-2-results.md": "2dd69146042d8e5d634e9ffef159006978e91eca0804e60cd253166b1db02274",
    "llm-dlc/tools/loop_review/turn_page.py": "ec3c1f462302dc17b94cec6bc9c473f0f0aaac1cadd0f9cf7978567906dbfc2b",
    "llm-dlc/tools/loop_review/turns.py": "593b7c6fb3e670f0cbc565a88339a15eba48c1e4cdd6cbe08f7857ec0175c4f4",
    "llm-dlc/tools/test_loop_engine.py": "759502b66432699c081ce542691503a0b7df6a779881f60fecc2a87f25a87a99"
  },
  "id": "survey-signed-prompts",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "Connect signed local turns on the Rust graph, audit the lost replies by indexed replay and let a reviewer follow each affected turn in the offline page.",
  "title": "Show which replies each independent prompt change would invalidate"
}
```
