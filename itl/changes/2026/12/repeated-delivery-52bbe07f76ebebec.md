# Interrupt both the worker and its replacement in every batch

Compare a complete sequence of recoveries with an uninterrupted journal. Use checkpoints to avoid replaying unaffected events in the original seeded comparison.

- [lib.rs](../../../../engine/bridge/src/lib.rs)
- [experiment.rs](../../../../engine/src/delivery/experiment.rs)
- [event_engine.rs](../../../../lib/tests/event_engine.rs)
- [getintheloop-north-star-2-results.md](../../../../llm-dlc/loops/getintheloop-north-star-2-results.md)
- [loop.py](../../../../llm-dlc/tools/loop.py)
- [outbox.py](../../../../llm-dlc/tools/loop_review/outbox.py)
- [recovery.md](../../../../llm-dlc/tools/loop_review/recovery.md)
- [test_loop_inbox.py](../../../../llm-dlc/tools/test_loop_inbox.py)

```json
{
  "brief": "getintheloop-north-star-2",
  "evidence": {
    "engine/bridge/src/lib.rs": "10d6c8aa7023a141f5ff546c252a642b36b134f08eb4f0e02943b31862c7d60b",
    "engine/src/delivery/experiment.rs": "947d21a2b3a5c8dbb90861b50af24a7651ca16aeb4205f4d9568d80aa22e6d61",
    "lib/tests/event_engine.rs": "1eb07ec3f5356c62a03818a8a763eeb1d408a23931f4bc827b3e2991693dae97",
    "llm-dlc/loops/getintheloop-north-star-2-results.md": "a639da56261592c189d3a5d984bd07148fda99252c02d52afd5e0a39ca72903e",
    "llm-dlc/tools/loop.py": "79fde562936fcf61d19df07b2a38dfbe4f40d5dc67d43bb5350093519b8a5053",
    "llm-dlc/tools/loop_review/outbox.py": "5f3a2dad5dab052d89d0538ee15f2b91a40889f7d6cccfae42542c24315daba3",
    "llm-dlc/tools/loop_review/recovery.md": "d9f8ffce89d24fab365b7c4b238423aac830d5cb9fbae04abb6e4b0c79241620",
    "llm-dlc/tools/test_loop_inbox.py": "ebdb1298b1a0092f516cccea94df50f18a4cbbd244efa2f81a9dc338a21333c3"
  },
  "id": "repeated-delivery",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "Compare a complete sequence of recoveries with an uninterrupted journal. Use checkpoints to avoid replaying unaffected events in the original seeded comparison.",
  "title": "Interrupt both the worker and its replacement in every batch"
}
```
