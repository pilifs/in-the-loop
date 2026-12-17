# Account for each notification and its current assembly attempt

The local importer checks both sides of delivery in one traversal. The Rust inventory reports exact matches and every exclusion. Historical and newly signed reviews retain their original v1 comparison.

- [lib.rs](../../../../engine/bridge/src/lib.rs)
- [bindings.rs](../../../../engine/src/bindings.rs)
- [getintheloop-north-star-2-results.md](../../../../llm-dlc/loops/getintheloop-north-star-2-results.md)
- [inbox_capture.py](../../../../llm-dlc/tools/loop_review/inbox_capture.py)
- [sharing.md](../../../../llm-dlc/tools/loop_review/sharing.md)
- [test_loop_inbox.py](../../../../llm-dlc/tools/test_loop_inbox.py)

```json
{
  "brief": "getintheloop-north-star-2",
  "evidence": {
    "engine/bridge/src/lib.rs": "01771f3f13cee1a4ecbea45bcfa48479e5a327aebc6f2b444663430983675faa",
    "engine/src/bindings.rs": "432a796d362e845c7eed21fec68d8536fd9202b5b0d5728c36f44ac50c518ddf",
    "llm-dlc/loops/getintheloop-north-star-2-results.md": "4a438c58c707b65a5577123861eff0deb889dd142a2fa32009fe0c79f266f781",
    "llm-dlc/tools/loop_review/inbox_capture.py": "7e4d967aaa8f2921d62fe701f7c4e0333cc250ed11df9c00605397761b996dca",
    "llm-dlc/tools/loop_review/sharing.md": "aae517f2594e3ce455859805b86d57c5a384f724cba159c619d5b293b3f0132b",
    "llm-dlc/tools/test_loop_inbox.py": "9e2eb78ab97b9771159f2d7e2d856a973719192fb06f185ad11a22503bffebf7"
  },
  "id": "audit-inbox-coverage",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "The local importer checks both sides of delivery in one traversal. The Rust inventory reports exact matches and every exclusion. Historical and newly signed reviews retain their original v1 comparison.",
  "title": "Account for each notification and its current assembly attempt"
}
```
