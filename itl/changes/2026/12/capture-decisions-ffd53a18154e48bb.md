# Require consistent record evidence for the selected renderer

Each record can reuse only its own matching decisions. Unknown rendering decisions require a fresh pass, and conflicting evidence stops capture.

- [capture-decisions.json](../../../../llm-dlc/regressions/strategies/capture-decisions.json)
- [specification.md](../../../../llm-dlc/specification.md)
- [capture_store.py](../../../../llm-dlc/tools/capture_store.py)
- [test_capture_variants.py](../../../../llm-dlc/tools/test_capture_variants.py)
- [Previous change](../../2026/12/capture-decisions-b4a3f5aedb5e8734.md)

```json
{
  "evidence": {
    "llm-dlc/regressions/strategies/capture-decisions.json": "0f24ce0e70e2302ffb1370702dff9e34e75d464e057e991e8f87616cbc371204",
    "llm-dlc/specification.md": "6924ab4cfd7db394f46eb406ffc034b6dbe89d3379afab2a0f974035ab7cf497",
    "llm-dlc/tools/capture_store.py": "e24c19939b6fa3d31b72d00b33145fc00b9b49209eebc94d493f64fc3e51bf1d",
    "llm-dlc/tools/test_capture_variants.py": "a89e4de1dc0a5e2df7b5bfcd5fedabf46db483dc4c76bd958356d497d1858d55"
  },
  "id": "capture-decisions",
  "kind": "correction",
  "previous": "itl/changes/2026/12/capture-decisions-b4a3f5aedb5e8734.md",
  "schema": "itl-change/v1",
  "scope": "Each record can reuse only its own matching decisions. Unknown rendering decisions require a fresh pass, and conflicting evidence stops capture.",
  "title": "Require consistent record evidence for the selected renderer"
}
```
