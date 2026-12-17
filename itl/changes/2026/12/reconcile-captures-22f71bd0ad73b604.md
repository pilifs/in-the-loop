# Transfer changes between independently pinned factory histories

Use the Rust merge for job identity and evidence continuity across four comparisons. Reconstruct a full later history from a canonical update and independently checked target digest, then repeat the ordinary review.

- [ARCHITECTURE.md](../../../../ARCHITECTURE.md)
- [transfer.rs](../../../../engine/bridge/src/transfer.rs)
- [revisions.rs](../../../../engine/src/revisions.rs)
- [event_engine.rs](../../../../lib/tests/event_engine.rs)
- [recheck.md](../../../../llm-dlc/tools/loop_review/recheck.md)
- [recheck.py](../../../../llm-dlc/tools/loop_review/recheck.py)
- [test_loop_revisions.py](../../../../llm-dlc/tools/test_loop_revisions.py)

```json
{
  "brief": "getintheloop-north-star-2",
  "evidence": {
    "ARCHITECTURE.md": "48bcac728fbb14567a1b9264971472a0262f1145374ff02aaf141a5d76f9d8e3",
    "engine/bridge/src/transfer.rs": "fa009e29fabbe896cf88ddd9b3f9dcdf10f5863d78a069ac542b294885847990",
    "engine/src/revisions.rs": "783c1af634e6f84a20988ec27ff45a192cdcd3e7651e3ebb4ca4ca7c1bf13277",
    "lib/tests/event_engine.rs": "35c068ba7a21647be85cc564b52da2bbb534b67f7a53e3430ab50ad9752061a8",
    "llm-dlc/tools/loop_review/recheck.md": "f91c8bcd54526278b4f1ce5e9c0f5cdaf2bd86c71a6b51467475c48e794ac907",
    "llm-dlc/tools/loop_review/recheck.py": "810219e235da189898c6dac5240dbb1366fa224b150e69e3280ffdbeebed4886",
    "llm-dlc/tools/test_loop_revisions.py": "2ecc8b00d4eb5a1e4415f9dc1c049751ab0e3c01bf58f7f8d36ba3f4a34ef21b"
  },
  "id": "reconcile-captures",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "Use the Rust merge for job identity and evidence continuity across four comparisons. Reconstruct a full later history from a canonical update and independently checked target digest, then repeat the ordinary review.",
  "title": "Transfer changes between independently pinned factory histories"
}
```
