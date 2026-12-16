# Recheck one edit at its original partition offset

Compare a fixed-position edit on a verified journal or snapshot tail with full replay, including requests and final slot states.

- [storage.rs](../../../../engine/examples/storage.rs)
- [indexed.rs](../../../../engine/src/indexed.rs)
- [journal.rs](../../../../engine/src/journal.rs)
- [event_engine.rs](../../../../lib/tests/event_engine.rs)
- [getintheloop-north-star-2-results.md](../../../../llm-dlc/loops/getintheloop-north-star-2-results.md)

```json
{
  "brief": "getintheloop-north-star-2",
  "evidence": {
    "engine/examples/storage.rs": "b934b8f7c04ecc3d1e9eb14dfd1cb9930225d4e176b1d1f247e64e057d9f1641",
    "engine/src/indexed.rs": "b52ae6f3daf5bda989d4b57dfc83f77c4cf8a6c2c8d7bf64451ad25315809583",
    "engine/src/journal.rs": "068e9dad7410e9b139ec9eae28c9bac50def4147825b15029c86c3545d729b89",
    "lib/tests/event_engine.rs": "fbdb4b064dbdcdc8f6915a726a723eb92af8cfc796093694f646eb1a240448ca",
    "llm-dlc/loops/getintheloop-north-star-2-results.md": "3ce8bf25162923f9e6f3368487382fe126e737080001619cc10dfc9632af80c1"
  },
  "id": "indexed-event-replay",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "Compare a fixed-position edit on a verified journal or snapshot tail with full replay, including requests and final slot states.",
  "title": "Recheck one edit at its original partition offset"
}
```
