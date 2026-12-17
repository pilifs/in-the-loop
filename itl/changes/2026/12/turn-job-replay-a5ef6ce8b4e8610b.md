# Trace lost replies to the jobs linked to each submitting turn

Match a pinned job capture to unique signed work cycles. Use the existing Rust dependency graph to count the linked submissions and historical passes behind each prompt change. Keep missing attributions visible and refuse a stale engine before importing clocks.

- [observations.rs](../../../../engine/bridge/src/observations.rs)
- [bindings.rs](../../../../engine/src/bindings.rs)
- [dependencies.rs](../../../../engine/src/dependencies.rs)
- [survey.rs](../../../../engine/src/turns/survey.rs)
- [event_engine.rs](../../../../lib/tests/event_engine.rs)
- [capture.py](../../../../llm-dlc/tools/loop_review/capture.py)
- [lineage.py](../../../../llm-dlc/tools/loop_review/lineage.py)
- [turn_page.py](../../../../llm-dlc/tools/loop_review/turn_page.py)
- [turns.md](../../../../llm-dlc/tools/loop_review/turns.md)
- [turns.py](../../../../llm-dlc/tools/loop_review/turns.py)
- [test_loop_lineage.py](../../../../llm-dlc/tools/test_loop_lineage.py)

```json
{
  "brief": "getintheloop-north-star-2",
  "evidence": {
    "engine/bridge/src/observations.rs": "18e35c314dae3a0f143b93b2973b3248e461b199e201131b9333f4a46c0c7a2c",
    "engine/src/bindings.rs": "fb51e9bbc2da39ae213b151c4e92d0757ad14c7b119d81ae980aabc821c8ac54",
    "engine/src/dependencies.rs": "e96f03f7c3acd5380d4ee68dff46a731467976ee339cee4b907e7b477e3f6a64",
    "engine/src/turns/survey.rs": "42d779b5ae26852867bdb31c7aca2e7357dd135ed9befde2e181320c29ce971b",
    "lib/tests/event_engine.rs": "73a5110fe186750654981d4adc829a0241671a9b22bf199a14264292696ff271",
    "llm-dlc/tools/loop_review/capture.py": "bd6265b405594d2af3ec6dd71529e4e585a3cff74790a80f632551a4e2c70816",
    "llm-dlc/tools/loop_review/lineage.py": "2c0a9a65f759e69ef9d1b9f4a30b5cf9875bdb295fe4162dfd173b6b2dc9c7de",
    "llm-dlc/tools/loop_review/turn_page.py": "47a156334fbeb0f11b1a58a709ce12720e6363973a06fb8a8785398fcfeab895",
    "llm-dlc/tools/loop_review/turns.md": "821ccae8d0b8eace3b34f5e90cbdec38516e49749e04b05878b61cb46a5457e3",
    "llm-dlc/tools/loop_review/turns.py": "4cfd4709ded8ec3832ab2630b05919e90128417b6afa97ac1f5546de06a2f0c1",
    "llm-dlc/tools/test_loop_lineage.py": "bb8b324ea9dd9a3f8b9db8b7822f1f8e12cd80919d4c43fe102dd4cb28ca6b33"
  },
  "id": "turn-job-replay",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "Match a pinned job capture to unique signed work cycles. Use the existing Rust dependency graph to count the linked submissions and historical passes behind each prompt change. Keep missing attributions visible and refuse a stale engine before importing clocks.",
  "title": "Trace lost replies to the jobs linked to each submitting turn"
}
```
