# Restore a working delivery partition from a checkpoint and fenced records

A fresh worker checks the stored issue, peer boundary and visible files before completing an interrupted batch. Rust streams each successor and the source reader independently checks every record during the final audit.

- [inbox.rs](../../../../engine/bridge/src/inbox.rs)
- [replica.rs](../../../../engine/bridge/src/replica.rs)
- [review_benchmark.py](../../../../engine/review_benchmark.py)
- [delivery.rs](../../../../engine/src/delivery.rs)
- [getintheloop-north-star-2-results.md](../../../../llm-dlc/loops/getintheloop-north-star-2-results.md)
- [journal.py](../../../../llm-dlc/tools/loop_review/journal.py)
- [Journal.java](../../../../llm-dlc/tools/loop_review/quorum/Journal.java)
- [driver.py](../../../../llm-dlc/tools/loop_review/quorum/driver.py)
- [partition.py](../../../../llm-dlc/tools/loop_review/quorum/partition.py)
- [recovery.md](../../../../llm-dlc/tools/loop_review/recovery.md)
- [test_loop_inbox.py](../../../../llm-dlc/tools/test_loop_inbox.py)

```json
{
  "brief": "getintheloop-north-star-2",
  "evidence": {
    "engine/bridge/src/inbox.rs": "53ef0d844ca972de0d5dbfc738a39ffefb34809087f3c11395a12eb7c8ed939e",
    "engine/bridge/src/replica.rs": "464f64e9545a758b7399240607012aac6d1f965dc3e397e08d4010386f54ba68",
    "engine/review_benchmark.py": "10a1e814e9c2c0ac7958a4e427927ddce389df81c45a2c76de710f97010552ee",
    "engine/src/delivery.rs": "9157a692e0b57775506433e3f5a1b95d2616b3433ae212361f0c683fe4fe6d78",
    "llm-dlc/loops/getintheloop-north-star-2-results.md": "16904bf774837b41292342c00407a15d8ebd560c4849d64d6aea6bbe967e6fed",
    "llm-dlc/tools/loop_review/journal.py": "e0cbde7ec2386b3228dbb7c3825fea88eebb4fff8f73b889547fcd90a9434dc8",
    "llm-dlc/tools/loop_review/quorum/Journal.java": "e276391bf86c976486b3dc37533c14854524a72a952d0a16ecf22fc8bc19d68f",
    "llm-dlc/tools/loop_review/quorum/driver.py": "1c8cffc5e3ec8bfce8666eb6d5b72e02bd407edf024f04f9c4ab041beabc5181",
    "llm-dlc/tools/loop_review/quorum/partition.py": "5a955c91bfa326d4fef8f65fa32b6ba005bde3996d6bbe7063bd6fa3725e1aae",
    "llm-dlc/tools/loop_review/recovery.md": "03f87cf3f1585d17956d6845637a37cb21e44de7fa5ad1e33fb5699aaa9f0080",
    "llm-dlc/tools/test_loop_inbox.py": "81ff8b22c08c0be626a7a5ad00edf954e1f6d42b4d14fe96719d45b98aea452c"
  },
  "id": "resume-replicated-inbox",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "A fresh worker checks the stored issue, peer boundary and visible files before completing an interrupted batch. Rust streams each successor and the source reader independently checks every record during the final audit.",
  "title": "Restore a working delivery partition from a checkpoint and fenced records"
}
```
