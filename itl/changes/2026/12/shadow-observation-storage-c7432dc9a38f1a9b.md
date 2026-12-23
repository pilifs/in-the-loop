# Close the gap between buffered capture and recorder shutdown

The recorder withdraws health before its final scan. Producers check health under the lane lock after the frame write. A busy lane gets a bounded retry, and a moved lane stops health renewal. The benchmark isolates opt-out time and reports lane lock deadlines separately.

- [lanes.rs](../../../../engine/local/src/inbox/lanes.rs)
- [recorder.rs](../../../../engine/local/src/inbox/recorder.rs)
- [test_bench.py](../../../../engine/tools/inbox_lab/test_bench.py)
- [test_cli.py](../../../../engine/tools/inbox_lab/test_cli.py)
- [Previous change](../../2026/12/shadow-observation-storage-5bdcc8649a8c63a4.md)

```json
{
  "evidence": {
    "engine/local/src/inbox/lanes.rs": "5c28bafb2293dcd0b102655be6b6afd278f614cf54bb4a685d18f0749620721f",
    "engine/local/src/inbox/recorder.rs": "5e2993b20f07103127d19a33295d497a70b875a411457a747f52c5e47450e59f",
    "engine/tools/inbox_lab/test_bench.py": "f1589f9ddb1de3d786bba74a389ad5193bbd83ea8b3a44a0a6af173b6fd884ac",
    "engine/tools/inbox_lab/test_cli.py": "0516dd67c254dea8c9efebf8c0958f89d03649e2025867ab14f37261de0946df"
  },
  "id": "shadow-observation-storage",
  "kind": "correction",
  "previous": "itl/changes/2026/12/shadow-observation-storage-5bdcc8649a8c63a4.md",
  "schema": "itl-change/v1",
  "scope": "The recorder withdraws health before its final scan. Producers check health under the lane lock after the frame write. A busy lane gets a bounded retry, and a moved lane stops health renewal. The benchmark isolates opt-out time and reports lane lock deadlines separately.",
  "title": "Close the gap between buffered capture and recorder shutdown"
}
```
