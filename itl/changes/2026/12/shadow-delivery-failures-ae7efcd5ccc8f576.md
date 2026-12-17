# Reproduce interrupted deliveries from a signed review

Run 500 seeded interruptions against a private memory sink. The Rust engine checks request proposals and acknowledgements. Both readers verify the first interruption and final shadow journal. The experiment confers no delivery authority.

- [lib.rs](../../../../engine/bridge/src/lib.rs)
- [delivery.rs](../../../../engine/src/delivery.rs)
- [experiment.rs](../../../../engine/src/delivery/experiment.rs)
- [simulation.rs](../../../../engine/src/journal/simulation.rs)
- [event_engine.rs](../../../../lib/tests/event_engine.rs)
- [loop.py](../../../../llm-dlc/tools/loop.py)
- [outbox.py](../../../../llm-dlc/tools/loop_review/outbox.py)
- [recovery.md](../../../../llm-dlc/tools/loop_review/recovery.md)
- [test_loop_engine.py](../../../../llm-dlc/tools/test_loop_engine.py)

```json
{
  "brief": "getintheloop-north-star-2",
  "evidence": {
    "engine/bridge/src/lib.rs": "2ddb236690a7fec495b1ed4d46e6084ad7fbb44b350d549a5c405def0f288a48",
    "engine/src/delivery.rs": "fdabeb83f7ed16244fc760da79e91f0f6ab6163058eb2cfeabc18299a3cbc59c",
    "engine/src/delivery/experiment.rs": "fe7fc457dd8742544665a772713ef9ea4b8770a623e89ae2a662e63f81973d9b",
    "engine/src/journal/simulation.rs": "ee4d49f03d20fb7f202d55883c99861bee3376734db245e8ddf282742d0463e4",
    "lib/tests/event_engine.rs": "cc48dde210481ec3e324aadcb44a0684e885eaf2ac0f72d9c6b7f88c772e28a1",
    "llm-dlc/tools/loop.py": "8a50b71bee0d2af940ee07fc8d799a288c5107867bf8fdf0ef2cffcd860eaa46",
    "llm-dlc/tools/loop_review/outbox.py": "9906c196ccd268c93201f874aa02ddf4307c8f17bbd561e06ed8b7e705c63219",
    "llm-dlc/tools/loop_review/recovery.md": "ec4625c6a6aed1ea29fe6e79dda226315fc2b41063e6d4bf98cfc797a9ed518d",
    "llm-dlc/tools/test_loop_engine.py": "4f0315070ab1e85e2af2e2fb0ce993d0b81307e34c534272e574c72160b42236"
  },
  "id": "shadow-delivery-failures",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "Run 500 seeded interruptions against a private memory sink. The Rust engine checks request proposals and acknowledgements. Both readers verify the first interruption and final shadow journal. The experiment confers no delivery authority.",
  "title": "Reproduce interrupted deliveries from a signed review"
}
```
