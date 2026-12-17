# Compute a minimum review plan on the shared Rust engine

One bounded search serves question, outcome and evidence priorities. It charges overlapping consequences once, preserves stable ties, and refuses to claim a minimum on exhaustion. Interactive edits reuse the verified question names and clock evidence.

- [cover.rs](../../../../engine/src/cover.rs)
- [event_engine.rs](../../../../lib/tests/event_engine.rs)
- [scope_minimum.py](../../../../llm-dlc/tools/loop_review/scope_minimum.py)
- [test_loop_engine.py](../../../../llm-dlc/tools/test_loop_engine.py)

```json
{
  "brief": "getintheloop-north-star-2",
  "evidence": {
    "engine/src/cover.rs": "2dda4b3a5b78771de02168f8194c7c0cf81cf262c1ec79217db7cd8531e20643",
    "lib/tests/event_engine.rs": "92acc80a10b4a8a995f7f36cfd06e5c7c30cbcfdb43533f3d00504bfb907b35b",
    "llm-dlc/tools/loop_review/scope_minimum.py": "dfa6cca0676c6d4769b4df6bdc1e64237aeaa81a787d0f422cdd8403a6c91ade",
    "llm-dlc/tools/test_loop_engine.py": "9b8de20ca790d677dbb38636fb3fbd1e44ba7737682cb37a1b185037149a67b7"
  },
  "id": "minimum-review-cover",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "One bounded search serves question, outcome and evidence priorities. It charges overlapping consequences once, preserves stable ties, and refuses to claim a minimum on exhaustion. Interactive edits reuse the verified question names and clock evidence.",
  "title": "Compute a minimum review plan on the shared Rust engine"
}
```
