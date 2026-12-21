# Trace a change between signed implementations to a worker request and a linked question

Compare two pinned local runner reviews on a shared baseline. Recompute on any new answer or scope and keep missing replies, typed differences and unsupported worker outcomes distinct.

- [limits.rs](../../../../engine/bridge/src/limits.rs)
- [review_benchmark.py](../../../../engine/review_benchmark.py)
- [difference.rs](../../../../engine/src/conditional/difference.rs)
- [replay.rs](../../../../engine/src/conditional/replay.rs)
- [event_engine.rs](../../../../lib/tests/event_engine.rs)
- [getintheloop-north-star-2-results.md](../../../../llm-dlc/loops/getintheloop-north-star-2-results.md)
- [contrast.py](../../../../llm-dlc/tools/loop_review/contrast.py)
- [proposal.py](../../../../llm-dlc/tools/loop_review/proposal.py)
- [scope_review.py](../../../../llm-dlc/tools/loop_review/scope_review.py)
- [witness.py](../../../../llm-dlc/tools/loop_review/witness.py)
- [test_loop_contrast.py](../../../../llm-dlc/tools/test_loop_contrast.py)

```json
{
  "brief": "getintheloop-north-star-2",
  "evidence": {
    "engine/bridge/src/limits.rs": "ec2c372f71aaf849054aa2ec2a39bea01a7fcce77b0a29fdcdf51c6883fd2b10",
    "engine/review_benchmark.py": "e95f6f930b8b833add054cb24c1efaa31a6c3180b2755f755991d16bbc2c97cb",
    "engine/src/conditional/difference.rs": "97c52ea784280f3a91510f916b3d7deb4dd754346f617e307a6087a7bf3bcd04",
    "engine/src/conditional/replay.rs": "aa8806b7ae196e0b345c7be5ba51f71d27cba3c2e834b32ba972c48c655ad9ea",
    "lib/tests/event_engine.rs": "51b29be7d25e962c60c942e746274cf90dfb138bf1835b74c38706c5311ffe23",
    "llm-dlc/loops/getintheloop-north-star-2-results.md": "c35b657e955ef05f4d13eff6592d602dec4187633bbf55de0e04d09fb5f46096",
    "llm-dlc/tools/loop_review/contrast.py": "a4c64dafa00b741666604f8caf2954e976bd9302010cfd76302d52b17e4d4975",
    "llm-dlc/tools/loop_review/proposal.py": "93ad35334178902287c6112216d1b37831f7bcee77eaaa7f77ebd5df28d1cca1",
    "llm-dlc/tools/loop_review/scope_review.py": "c4e1dacaf978940f0c8997d25f66d167fe7d9bcb268c355c9e5a30fc1f2b043d",
    "llm-dlc/tools/loop_review/witness.py": "c8421508bfd11c5aab63e62eab4275a88fb25e736c86b5c1d41f99811a07499f",
    "llm-dlc/tools/test_loop_contrast.py": "0e7ea91a03a3c73c3555eedcb585b013a1360f9fdef91111575ccc3a2eead5c0"
  },
  "id": "signed-implementation-comparison",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "Compare two pinned local runner reviews on a shared baseline. Recompute on any new answer or scope and keep missing replies, typed differences and unsupported worker outcomes distinct.",
  "title": "Trace a change between signed implementations to a worker request and a linked question"
}
```
