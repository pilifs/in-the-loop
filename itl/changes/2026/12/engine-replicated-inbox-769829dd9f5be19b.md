# Replay replicated delivery frames in a standalone reader and the failure simulator

Three peer processes commit native journal frames. Reconnects and duplicate retries check the original header. The existing signed review and inbox packets still reproduce. A clean restoration and 500 seeded interruptions reproduced the complete binary journal for 213 deliveries.

- [ARCHITECTURE.md](../../../../ARCHITECTURE.md)
- [replica.rs](../../../../engine/bridge/src/replica.rs)
- [delivery.rs](../../../../engine/src/delivery.rs)
- [experiment.rs](../../../../engine/src/delivery/experiment.rs)
- [event_engine.rs](../../../../lib/tests/event_engine.rs)
- [getintheloop-north-star-2-results.md](../../../../llm-dlc/loops/getintheloop-north-star-2-results.md)
- [loop.py](../../../../llm-dlc/tools/loop.py)
- [journal.py](../../../../llm-dlc/tools/loop_review/journal.py)
- [outbox.py](../../../../llm-dlc/tools/loop_review/outbox.py)
- [Journal.java](../../../../llm-dlc/tools/loop_review/quorum/Journal.java)
- [driver.py](../../../../llm-dlc/tools/loop_review/quorum/driver.py)
- [partition.py](../../../../llm-dlc/tools/loop_review/quorum/partition.py)
- [rehearse.py](../../../../llm-dlc/tools/loop_review/quorum/rehearse.py)
- [recovery.md](../../../../llm-dlc/tools/loop_review/recovery.md)
- [test_loop_inbox.py](../../../../llm-dlc/tools/test_loop_inbox.py)

```json
{
  "brief": "getintheloop-north-star-2",
  "evidence": {
    "ARCHITECTURE.md": "55e84f2837c1db218ae1c04e3132b1b5415bc8dc908a4adafac783a8914597b8",
    "engine/bridge/src/replica.rs": "125d7fb1a7de2bb84417179403cc24f731fc70ae2d223c6cdc30754dfbf74917",
    "engine/src/delivery.rs": "4c1e64631c70472e8542c746c8c74ad9c2f5ea45a87216844ded83268a032eed",
    "engine/src/delivery/experiment.rs": "2f94b602c2bc3474a6219b6e5c96fe1522156ea33b36cf9fb8c4735cf819512e",
    "lib/tests/event_engine.rs": "4b678b784840f83b099abc70916332669135502b8146b705af939e0df3cecbad",
    "llm-dlc/loops/getintheloop-north-star-2-results.md": "2fe030a41b05e0453460720aa81ddb334ed8eeb5e2d6aee54079dd0c3a57affb",
    "llm-dlc/tools/loop.py": "8b2502614a8166f1d52907a5d1bd06c3b57ce66626ca5a43d1146a9f15cbd610",
    "llm-dlc/tools/loop_review/journal.py": "c15b44dc135722cc52219200e25c30ce5d84ac77d0d245af5f86fd4a9b70cd70",
    "llm-dlc/tools/loop_review/outbox.py": "8757362913bb26abd6e849b78cf32496c3d5366d02623467dd744a881ceb90f4",
    "llm-dlc/tools/loop_review/quorum/Journal.java": "d3c35896711119f6d72465ab66670cc10ba35e746576fc94bd167931281ee472",
    "llm-dlc/tools/loop_review/quorum/driver.py": "a62c0f08a2664d65b02dab5faaba43d52585e6c4cf6ff259d7956c3cc2be3513",
    "llm-dlc/tools/loop_review/quorum/partition.py": "b5bf07d379153e44808862cb7d3ca623e98c3843b7890c1bea3aceb8fd552dd9",
    "llm-dlc/tools/loop_review/quorum/rehearse.py": "0391019cd94a29393c3c1f0fc2ca3f15cb3558de5ccf3206961823c2cc3c028d",
    "llm-dlc/tools/loop_review/recovery.md": "7c53b897af69f06c20b8a60578b4e85741a5f9b9884aab0bf7e7610d7c09614b",
    "llm-dlc/tools/test_loop_inbox.py": "ab4b9987fe980a69455edb06e51dec5ff00a943cd51841a93bf35af735a2e9b7"
  },
  "id": "engine-replicated-inbox",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "Three peer processes commit native journal frames. Reconnects and duplicate retries check the original header. The existing signed review and inbox packets still reproduce. A clean restoration and 500 seeded interruptions reproduced the complete binary journal for 213 deliveries.",
  "title": "Replay replicated delivery frames in a standalone reader and the failure simulator"
}
```
