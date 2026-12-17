# Verify newly arrived turn receipts once before sharing interruptions

The Rust continuity log admits complete batches and advances their evidence index. The private script interface emits reproducible updates and keeps the previous selection intact on refusal.

- [evidence.rs](../../../../engine/bridge/src/evidence.rs)
- [lib.rs](../../../../engine/bridge/src/lib.rs)
- [review_benchmark.py](../../../../engine/review_benchmark.py)
- [continuity.rs](../../../../engine/src/continuity.rs)
- [event_engine.rs](../../../../lib/tests/event_engine.rs)
- [turns.md](../../../../llm-dlc/tools/loop_review/turns.md)
- [turns.py](../../../../llm-dlc/tools/loop_review/turns.py)
- [test_loop_selection.py](../../../../llm-dlc/tools/test_loop_selection.py)

```json
{
  "brief": "getintheloop-north-star-2",
  "evidence": {
    "engine/bridge/src/evidence.rs": "2a96efe23784e8aec1093f4b668dae0bb96e5223e206b38e636e5fad9fb94767",
    "engine/bridge/src/lib.rs": "a38fce75354aff91bab5495ee4c3ec2e1c5589cd569b92dff21a1ebdba3f3245",
    "engine/review_benchmark.py": "369b9048d0f1933eb6ae27d9a8c854145ce3e3cc4c325b03accdf3773a3163b9",
    "engine/src/continuity.rs": "4283aa130ec7831636820989c6231a8f072e39a14cd2ae57ac98cd2b07aa6b27",
    "lib/tests/event_engine.rs": "590abf9b02951ed8941c174980f3b17b94c3f591ea5b59ea3f7599908214a713",
    "llm-dlc/tools/loop_review/turns.md": "dcd31795d90eb132ede26763fe35906571f075eddd2fe84c720294a89e969b03",
    "llm-dlc/tools/loop_review/turns.py": "0e059e4fa9a1cf44552cd47aa0798f3d1553c55caaf1d5649528ceecfa7f04ee",
    "llm-dlc/tools/test_loop_selection.py": "1e07d3eb420287565744cc1a8afc1a8d96877c6965d375fc25959ce9074114c9"
  },
  "id": "stream-signed-turn-updates",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "The Rust continuity log admits complete batches and advances their evidence index. The private script interface emits reproducible updates and keeps the previous selection intact on refusal.",
  "title": "Verify newly arrived turn receipts once before sharing interruptions"
}
```
