# Recover the original signed turn projection before reviewing a prompt edit

An offline reviewer can export or verify an ordinary v1 engine journal. Full and snapshot-backed histories compare one changed input against every recorded decision in its suffix. The turn reader checks proposed receipts against cold replay and keeps proposed requests separate from committed effects. Adapter signatures cover the original observations alone.

- [observations.rs](../../../../engine/bridge/src/observations.rs)
- [review_benchmark.py](../../../../engine/review_benchmark.py)
- [comparison.rs](../../../../engine/src/journal/comparison.rs)
- [trace.rs](../../../../engine/src/turns/trace.rs)
- [event_engine.rs](../../../../lib/tests/event_engine.rs)
- [turn_journal.py](../../../../llm-dlc/tools/loop_review/turn_journal.py)
- [turns.py](../../../../llm-dlc/tools/loop_review/turns.py)
- [test_loop_engine.py](../../../../llm-dlc/tools/test_loop_engine.py)

```json
{
  "brief": "getintheloop-north-star-2",
  "evidence": {
    "engine/bridge/src/observations.rs": "4d1ca899eaa90c28a514da3d02f7f2a0bc69e389ca45a9c2b53959a49ad4c28b",
    "engine/review_benchmark.py": "b3576c85c55088441384d2319a654adb1d454e7600b60813fc3987148ae7b66a",
    "engine/src/journal/comparison.rs": "0203546d4edda45259c8e76b3d4a26284f0e307b237d66209125b598ff3f7e3e",
    "engine/src/turns/trace.rs": "546591bc1a113b58551dc4ba35d037867d828114ebdcb4820b2c308b061168f3",
    "lib/tests/event_engine.rs": "073c083f9e194d7f25853d976e7386b26140cb3415ed7a8e5918bfe0a075e10d",
    "llm-dlc/tools/loop_review/turn_journal.py": "c46760a9868fdc60c9d052d705e1018a9f403c7d189ff6d7af31cbf3be5a72ba",
    "llm-dlc/tools/loop_review/turns.py": "1bfbdb2b9f90b2ce918d512a42d8d88ac02e62f47c1b7293b4d1d3214c7ce603",
    "llm-dlc/tools/test_loop_engine.py": "465bce9a086d7580303f3710754da4c0c15564fc704f8e1e1e58c7e52cbd225e"
  },
  "id": "prompt-journal-edits",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "An offline reviewer can export or verify an ordinary v1 engine journal. Full and snapshot-backed histories compare one changed input against every recorded decision in its suffix. The turn reader checks proposed receipts against cold replay and keeps proposed requests separate from committed effects. Adapter signatures cover the original observations alone.",
  "title": "Recover the original signed turn projection before reviewing a prompt edit"
}
```
