# Measure proof latency during a disposable cleanup pass

Compare unpack, TLC and fingerprint timings with idle controls. Require a complete proof during cleanup. Small rehearsals also recover an interrupted trim with cleanup switched off.

- [cleanup-impact.manifest.json](../../../../verification/storage/cleanup-impact.manifest.json)
- [cleanup_impact.py](../../../../verification/storage/cleanup_impact.py)
- [cleanup_trial.py](../../../../verification/storage/cleanup_trial.py)
- [test_cleanup_impact.py](../../../../verification/storage/test_cleanup_impact.py)

```json
{
  "evidence": {
    "verification/storage/cleanup-impact.manifest.json": "5d81a7daae018cd267237ddab41e9b5418749bc4adac50d6666c128821b295b2",
    "verification/storage/cleanup_impact.py": "d6f483f623ebfee5f85abccee7d60ae401add92c4c7651f8f0dd06da9c8458f2",
    "verification/storage/cleanup_trial.py": "1adde055d18e5515e8ebbd2d6d385692e07333715acb6df4c25fc6f4c6de17b6",
    "verification/storage/test_cleanup_impact.py": "4adcce24dc2a0518eec5866d68a8743c15473640d6897118a08c28d5ad49dcd9"
  },
  "id": "proof-cleanup-impact",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "Compare unpack, TLC and fingerprint timings with idle controls. Require a complete proof during cleanup. Small rehearsals also recover an interrupted trim with cleanup switched off.",
  "title": "Measure proof latency during a disposable cleanup pass"
}
```
