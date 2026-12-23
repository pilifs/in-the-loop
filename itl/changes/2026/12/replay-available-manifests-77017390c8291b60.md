# Replay available merges even when a refused series is absent

Check the availability of unmerged revisions separately. Batch the comparisons with each merge base and stream manifest blobs from Git in order.

- [test_replay.py](../../../../lib/tools/test_replay.py)
- [component.py](../../../../replays/manifests/component.py)

```json
{
  "evidence": {
    "lib/tools/test_replay.py": "9d7602c8e7175bb556ad0208cd599ae0017dd89d85d2b1d99259a6118be952fc",
    "replays/manifests/component.py": "bf7e7fcd6aad8ab02a6a1eb7fed9cab36faeed03b0a674d741090e767e2de93b"
  },
  "id": "replay-available-manifests",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "Check the availability of unmerged revisions separately. Batch the comparisons with each merge base and stream manifest blobs from Git in order.",
  "title": "Replay available merges even when a refused series is absent"
}
```
