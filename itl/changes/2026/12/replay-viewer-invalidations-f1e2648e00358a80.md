# Read saved writer progress without installing the viewer

Saved ITL status and the live ledger share viewer invalidation rules. Reading a snapshot no longer loads the exporter or requires the site policy.

- [test_factory_events.py](../../../../llm-dlc/tools/test_factory_events.py)
- [viewer_invalidations.py](../../../../llm-dlc/tools/viewer_invalidations.py)
- [snapshot_inventory.py](../../../../llm-dlc/tools/viewer_snapshot/snapshot_inventory.py)
- [writer_events.py](../../../../llm-dlc/tools/writer_events.py)

```json
{
  "brief": "getintheloop-events-north-star",
  "evidence": {
    "llm-dlc/tools/test_factory_events.py": "79c67d3f3e8194b486fb60a5f13d44df9a91d6943f8b0a36ecfc17f8bcdeaf5b",
    "llm-dlc/tools/viewer_invalidations.py": "b338234fbde306084843592e2a8fa9a1ca48e052cbcf11327871a3325e7a44e8",
    "llm-dlc/tools/viewer_snapshot/snapshot_inventory.py": "110b1db4f6bb5efe3af3faf4f9dcba34ef2434d8e747459243e6f2d907e9d3cd",
    "llm-dlc/tools/writer_events.py": "a84b26d5c55ba22b6d118506eb7256ac03c405279ac7dad95184de0d7e7c2537"
  },
  "id": "replay-viewer-invalidations",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "Saved ITL status and the live ledger share viewer invalidation rules. Reading a snapshot no longer loads the exporter or requires the site policy.",
  "title": "Read saved writer progress without installing the viewer"
}
```
