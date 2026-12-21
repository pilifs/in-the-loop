# Recover a writer after losing a grant reply

The engine persists one proposed successor and requires a fresh conditional win before a connection can append. Generated schedules include a delayed grant racing recovery.

- [ARCHITECTURE.md](../../../../ARCHITECTURE.md)
- [README.md](../../../../engine/README.md)
- [handoff.rs](../../../../engine/examples/handoff.rs)
- [journal.rs](../../../../engine/src/journal.rs)
- [handoff.rs](../../../../engine/src/journal/handoff.rs)
- [event_engine.rs](../../../../lib/tests/event_engine.rs)
- [getintheloop-north-star-2-results.md](../../../../llm-dlc/loops/getintheloop-north-star-2-results.md)

```json
{
  "brief": "getintheloop-north-star-2",
  "evidence": {
    "ARCHITECTURE.md": "330698f7b0e8c299a7140068363330e39b57b454c386d21967519b69d78c0a4c",
    "engine/README.md": "b56a0e22326bc66f47dd5bea565e3835611c7f4a1dc97c754d81ab01c8b66af7",
    "engine/examples/handoff.rs": "a9270250e0b9fdd418a656716a9158b025af93e8457ff5488ad0855b95a1fcf1",
    "engine/src/journal.rs": "15c536e8e62c24f1bb961c1ec621bfb6ef08a8fcd17cce90ffd4241790327ab2",
    "engine/src/journal/handoff.rs": "9b96bf695dc9ec7cd42479b964c67e9984acb3252682df73ea6419c7aaebde92",
    "lib/tests/event_engine.rs": "f2ac6aec412a3f1b9c6c5a1da989750489d5776c1c8f09cd5286083ea4b88c99",
    "llm-dlc/loops/getintheloop-north-star-2-results.md": "dd39303f438560b615314f2cf8c1f697f52e9a240723600b51cb0a8b67454ce4"
  },
  "id": "engine-writer-handoff",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "The engine persists one proposed successor and requires a fresh conditional win before a connection can append. Generated schedules include a delayed grant racing recovery.",
  "title": "Recover a writer after losing a grant reply"
}
```
