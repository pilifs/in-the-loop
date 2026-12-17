# Compare an interrupted repair with a fresh three-peer recovery

Rebuild the confirmed delivery in Rust. Verify the payload and transport commitments and export the intermediate packet for the stand-alone reader. Compare the simulation with two independent replacement processes in isolation.

- [inbox.rs](../../../../engine/bridge/src/inbox.rs)
- [replica.rs](../../../../engine/bridge/src/replica.rs)
- [delivery.rs](../../../../engine/src/delivery.rs)
- [experiment.rs](../../../../engine/src/delivery/experiment.rs)
- [event_engine.rs](../../../../lib/tests/event_engine.rs)
- [getintheloop-north-star-2-results.md](../../../../llm-dlc/loops/getintheloop-north-star-2-results.md)
- [outbox.py](../../../../llm-dlc/tools/loop_review/outbox.py)
- [driver.py](../../../../llm-dlc/tools/loop_review/quorum/driver.py)
- [partition.py](../../../../llm-dlc/tools/loop_review/quorum/partition.py)
- [rehearse.py](../../../../llm-dlc/tools/loop_review/quorum/rehearse.py)
- [recovery.md](../../../../llm-dlc/tools/loop_review/recovery.md)
- [test_loop_inbox.py](../../../../llm-dlc/tools/test_loop_inbox.py)

```json
{
  "brief": "getintheloop-north-star-2",
  "evidence": {
    "engine/bridge/src/inbox.rs": "db18d40e74be870396617d1c7a8ae00f81b8a554212ab3bc1a7f9eb13fa4a3b9",
    "engine/bridge/src/replica.rs": "dda42a3e4f1f2b82b5c70a624e6773862a3714af98767683560e51dccf43c608",
    "engine/src/delivery.rs": "b620ef02721d13df57e3417229103fe3bc649038a9504a7d0061bf0b2b8a37bd",
    "engine/src/delivery/experiment.rs": "200758aab791ab4a0e4ba08a8e2ee701e145ede2939ac77dce5c53697c767787",
    "lib/tests/event_engine.rs": "a48348155d79ad819935ca77a89c4cced01658c6ca1cb43ec81428432702d00f",
    "llm-dlc/loops/getintheloop-north-star-2-results.md": "abd40705437dd6ea120228bb1a3fcb4684d4ff5728ae48e4865bdb4f23d08b1c",
    "llm-dlc/tools/loop_review/outbox.py": "2477c9664947d2ad22446487672e7c1c6a6ade87b2dc2d2a3c708a4682123cde",
    "llm-dlc/tools/loop_review/quorum/driver.py": "eae1700c9a45fd59961c2c2296e733f3de5b0f9900073c123e647c9ccc7159a4",
    "llm-dlc/tools/loop_review/quorum/partition.py": "e5bb18aee592006a665d38dbf83cf9c4423d6a09e73855defb462836e0e72f7a",
    "llm-dlc/tools/loop_review/quorum/rehearse.py": "9ce302c638313f6fa7a1e3f58d5592a16d277e978d37b056532fd013c83740d4",
    "llm-dlc/tools/loop_review/recovery.md": "ebe3b1e60884dd193ee66e6626fbc36615abcccd67d5e7eb27f9dedab9c0afc2",
    "llm-dlc/tools/test_loop_inbox.py": "b4c914c555dd018bd9a8a452420614d350dd9cb85a019c386696d02b29d613f3"
  },
  "id": "delivery-repair-export",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "Rebuild the confirmed delivery in Rust. Verify the payload and transport commitments and export the intermediate packet for the stand-alone reader. Compare the simulation with two independent replacement processes in isolation.",
  "title": "Compare an interrupted repair with a fresh three-peer recovery"
}
```
