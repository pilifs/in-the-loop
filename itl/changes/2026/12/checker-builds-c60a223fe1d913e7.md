# Measure the limits of cross-tree checker reuse

Two build steps took 653.445 wall seconds and produced the same reported checker digest as the trial. The offline comparison found no safe new reuse under the current origin rules. The build time is an upper bound. Actual savings are unknown.

- [README.md](../../../../verification/experiments/checker-builds/README.md)
- [compare.py](../../../../verification/experiments/checker-builds/compare.py)
- [predictions.json](../../../../verification/experiments/checker-builds/predictions.json)

```json
{
  "evidence": {
    "verification/experiments/checker-builds/README.md": "b7b357471661c858e68cd33ffbedf46cf04bd8ff917694c08a0edaca7e96afe2",
    "verification/experiments/checker-builds/compare.py": "35ac86e05fab3cdac7953ecd94aa94fbe1149a2f1a2bb76d635be23ede399a71",
    "verification/experiments/checker-builds/predictions.json": "316d306ef70851d79db29788d7070ba8aec2fb4ed84c07368691feee240cab93"
  },
  "id": "checker-builds",
  "kind": "finding",
  "schema": "itl-change/v1",
  "scope": "Two build steps took 653.445 wall seconds and produced the same reported checker digest as the trial. The offline comparison found no safe new reuse under the current origin rules. The build time is an upper bound. Actual savings are unknown.",
  "title": "Measure the limits of cross-tree checker reuse"
}
```
