# Keep closed receipt gaps local and flag replaced handoff bases

A historical merge can disappear when the line is replaced even if its incoming revision remains. Keep that evidence with the closed round and identify open work built on removed history.

- [pairs.py](../../../../factory/rules/pairs.py)
- [pair_evidence.py](../../../../factory/services/pair_evidence.py)
- [made-up-replaced-line.json](../../../../replays/pairs/made-up-replaced-line.json)

```json
{
  "evidence": {
    "factory/rules/pairs.py": "337792afe4052c104e35e040245dc0b1a888dc8b06f679b4cbbc0839f69ddf6e",
    "factory/services/pair_evidence.py": "4309d5bb81079d498ef3e3df11ac81c6613d16227ee4727c9c5fdebb8d92763a",
    "replays/pairs/made-up-replaced-line.json": "658a2a3d821bd085582f8cc5da60d5878069edb236c01aca3c0adcd90b154cb7"
  },
  "id": "pairs-desk-replaced-line",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "A historical merge can disappear when the line is replaced even if its incoming revision remains. Keep that evidence with the closed round and identify open work built on removed history.",
  "title": "Keep closed receipt gaps local and flag replaced handoff bases"
}
```
