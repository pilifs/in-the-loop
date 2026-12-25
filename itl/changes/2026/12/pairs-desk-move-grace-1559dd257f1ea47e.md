# Keep short workspace moves quiet in the pair desk

Retain the move intent immediately and suggest intervention only when the recorded move remains pending for one observation interval or the clock is unreliable.

- [pairs.py](../../../../factory/rules/pairs.py)
- [made-up-brief-move.json](../../../../replays/pairs/made-up-brief-move.json)

```json
{
  "evidence": {
    "factory/rules/pairs.py": "c15bb416387dd4bbd7d193ee8e1643ecac30e864f5a2fa6c58568d2863ba9915",
    "replays/pairs/made-up-brief-move.json": "8e724328f00261b451421c3cecbc0b69b43d7c2a939392d3774f3f7659829623"
  },
  "id": "pairs-desk-move-grace",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "Retain the move intent immediately and suggest intervention only when the recorded move remains pending for one observation interval or the clock is unreliable.",
  "title": "Keep short workspace moves quiet in the pair desk"
}
```
