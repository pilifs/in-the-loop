# Verify signed exchanges and reproduce reports from their original bytes

Rust checks canonical event envelopes and chain positions. Python authenticates each original body and pins mutable inputs before replay. A caller can no longer extend a two-record prefix into a passing review under the shorter digest.

- [ARCHITECTURE.md](../../../../ARCHITECTURE.md)
- [lib.rs](../../../../engine/bridge/src/lib.rs)
- [record.rs](../../../../engine/bridge/src/record.rs)
- [getintheloop-north-star-2-results.md](../../../../llm-dlc/loops/getintheloop-north-star-2-results.md)
- [files.py](../../../../llm-dlc/tools/loop_review/files.py)
- [proposal.py](../../../../llm-dlc/tools/loop_review/proposal.py)
- [scope_exchange.py](../../../../llm-dlc/tools/loop_review/scope_exchange.py)
- [scope_review.py](../../../../llm-dlc/tools/loop_review/scope_review.py)
- [turns.py](../../../../llm-dlc/tools/loop_review/turns.py)
- [witness.md](../../../../llm-dlc/tools/loop_review/witness.md)
- [witness.py](../../../../llm-dlc/tools/loop_review/witness.py)
- [test_loop_exchange.py](../../../../llm-dlc/tools/test_loop_exchange.py)

```json
{
  "brief": "getintheloop-north-star-2",
  "evidence": {
    "ARCHITECTURE.md": "45b7d8bfb4bd040e47c78ab96cdd5d7f4b82f45eb92c49371602712c98b09fdc",
    "engine/bridge/src/lib.rs": "058a511ab3523f31320fe23ad55762c4b1bb7cc6f0766b25cdb48b9891ccbdbc",
    "engine/bridge/src/record.rs": "cf1ee7b968eb285baf1863cd0001fc089b9e37beb4de44dc2af4283a5b851b43",
    "llm-dlc/loops/getintheloop-north-star-2-results.md": "d18cea9342e4c6e3c71d3b029194b68ddde987c136007b3567e8df5d3db63799",
    "llm-dlc/tools/loop_review/files.py": "f805d967401b169d260a70176d06f56ff3098b1332aa996edeca8b61a9559679",
    "llm-dlc/tools/loop_review/proposal.py": "95498fa505ade436b4acdb3fa580717501f770b3278bf50d28c82caa68e4a7b4",
    "llm-dlc/tools/loop_review/scope_exchange.py": "2ac40ea2cf33a2534439e045360d8ffb1a4c3a12dddd5ea7a5c131a58f5a42ec",
    "llm-dlc/tools/loop_review/scope_review.py": "f03fbfd83c83cf8534bbafbb145cd5a7fef838e5a60db91db19db58789e3895b",
    "llm-dlc/tools/loop_review/turns.py": "a1a28d8f1896ac0b788065b99a67f2940b6f93f0fca86eb8a6a403af5bac4bec",
    "llm-dlc/tools/loop_review/witness.md": "45eff931b77590d095f4dd712e5d569356089dc1f12799ea34bef60e0b197e4c",
    "llm-dlc/tools/loop_review/witness.py": "34ceb3ec884b57c6f146b9e3ce4c23428b2331952e3dca034f51334f6d01ef25",
    "llm-dlc/tools/test_loop_exchange.py": "1a92ec6eb3e5af08f4d400cb376eb8d18e7881eb09d2ddf7a18c50b32b62097a"
  },
  "id": "witness-record-bytes",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "Rust checks canonical event envelopes and chain positions. Python authenticates each original body and pins mutable inputs before replay. A caller can no longer extend a two-record prefix into a passing review under the shorter digest.",
  "title": "Verify signed exchanges and reproduce reports from their original bytes"
}
```
