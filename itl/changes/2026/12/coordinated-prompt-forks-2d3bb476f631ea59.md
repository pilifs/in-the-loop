# Combine prompt proposals on the same signed history

The Rust engine checks the original replies, follows shared session and run context, and audits coordinated changes against full replay. The offline reader reproduces the journal and withholds every answer whose context changed.

- [observations.rs](../../../../engine/bridge/src/observations.rs)
- [forks.rs](../../../../engine/src/turns/forks.rs)
- [trace.rs](../../../../engine/src/turns/trace.rs)
- [event_engine.rs](../../../../lib/tests/event_engine.rs)
- [turn_journal.py](../../../../llm-dlc/tools/loop_review/turn_journal.py)
- [turns.py](../../../../llm-dlc/tools/loop_review/turns.py)
- [test_loop_engine.py](../../../../llm-dlc/tools/test_loop_engine.py)

```json
{
  "brief": "getintheloop-north-star-2",
  "evidence": {
    "engine/bridge/src/observations.rs": "56b972cd5eae13f4fc1c3dacb8c448f8795298f2f7e6edf5a5af29c2c23ee44d",
    "engine/src/turns/forks.rs": "1ef8d4de362d38b92b9a944c34891e0d166e675364142f0b3ef4415cdf767cc0",
    "engine/src/turns/trace.rs": "42649328f062a47b0766bafb59148b7a513906499758781b118172cdf00fa2ed",
    "lib/tests/event_engine.rs": "f7f2ff135bf06f3728321d56766d9c72999ea3afb9933a389c76e840bc43a60e",
    "llm-dlc/tools/loop_review/turn_journal.py": "851192ed4dbe9298cf432f8f088e19f46aee4d68fc6086b2d6464289bc2d6062",
    "llm-dlc/tools/loop_review/turns.py": "59dbb4d573f16066b5a805a9f8465db700c615c7871219685d26fdb4ab784e14",
    "llm-dlc/tools/test_loop_engine.py": "6d37d32ea65699ccc74f07f26a2b463946c7057c5753a198540426d8c5d2debf"
  },
  "id": "coordinated-prompt-forks",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "The Rust engine checks the original replies, follows shared session and run context, and audits coordinated changes against full replay. The offline reader reproduces the journal and withholds every answer whose context changed.",
  "title": "Combine prompt proposals on the same signed history"
}
```
