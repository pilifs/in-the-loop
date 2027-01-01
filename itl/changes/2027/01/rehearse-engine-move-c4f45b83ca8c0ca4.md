# Rehearse a Rust workspace move before relocating the engine

Compare a disposable move or the proposed commit with its parent. At the old layout the workspace graph survives, but test discovery, one Rust fixture and the release paths need changes before moving.

- [rehearse_engine.py](../../../../factory/services/rehearse_engine.py)
- [test_rehearse_engine.py](../../../../factory/test_rehearse_engine.py)
- [made-up-engine.json](../../../../replays/build-boundaries/made-up-engine.json)

```json
{
  "evidence": {
    "factory/services/rehearse_engine.py": "804b8a9d19155073c6e5e080ba7ead568f38e91b58efa1f5b4422c15ca314229",
    "factory/test_rehearse_engine.py": "467b9adb2a7bd5805c50f8f64d6b17a7fff8607f7dbefc7348179578257afd05",
    "replays/build-boundaries/made-up-engine.json": "a00a047e97c9a4b15416988d012d86459d422beec47591fcbd84940e6a4af8ac"
  },
  "id": "rehearse-engine-move",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "Compare a disposable move or the proposed commit with its parent. At the old layout the workspace graph survives, but test discovery, one Rust fixture and the release paths need changes before moving.",
  "title": "Rehearse a Rust workspace move before relocating the engine"
}
```
