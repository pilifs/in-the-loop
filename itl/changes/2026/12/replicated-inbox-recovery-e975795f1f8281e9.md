# Recover reviewed notifications across leader and worker loss

Replay the signed inbox proposal on three local ZooKeeper members, restore a partial delivery on fresh peers and check the earlier journal and output digests offline.

- [outbox.py](../../../../llm-dlc/tools/loop_review/outbox.py)
- [Journal.java](../../../../llm-dlc/tools/loop_review/quorum/Journal.java)
- [driver.py](../../../../llm-dlc/tools/loop_review/quorum/driver.py)
- [recovery.md](../../../../llm-dlc/tools/loop_review/recovery.md)

```json
{
  "brief": "getintheloop-north-star",
  "evidence": {
    "llm-dlc/tools/loop_review/outbox.py": "25f3e07cdece72283e886ec803e884418c2fc8635ac1962bede550e9469f733d",
    "llm-dlc/tools/loop_review/quorum/Journal.java": "20ade5f2bf85f5e45e381dfaa148bec8470c19de9271fada6604db034700e2c0",
    "llm-dlc/tools/loop_review/quorum/driver.py": "32c1f7b1501f7b7b3d5a82ad3ddf4f8e92afef68c83f38cbb9cbd2aa72fcec59",
    "llm-dlc/tools/loop_review/recovery.md": "c0f06bc55f8dccdf23144edf46242ab32206b9e9ec4ad37a0675f96758edbc84"
  },
  "id": "replicated-inbox-recovery",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "Replay the signed inbox proposal on three local ZooKeeper members, restore a partial delivery on fresh peers and check the earlier journal and output digests offline.",
  "title": "Recover reviewed notifications across leader and worker loss"
}
```
