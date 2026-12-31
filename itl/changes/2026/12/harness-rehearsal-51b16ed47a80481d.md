# Rehearse agent turns through the plugin catalog with stand-ins

Start, resume, stop, compact and recover a turn for the clients that have each ability. A missing, damaged or changed session never becomes a new conversation, and a lost turn is never sent twice. Only stand-ins can be reached. The loops start live turns as before.

- [README.md](../../../../factory/clients/README.md)
- [harness_execution.py](../../../../factory/clients/harness_execution.py)
- [test_harness_execution.py](../../../../factory/test_harness_execution.py)
- [component.py](../../../../replays/harness-turns/component.py)
- [restructure.md](../../../../restructure.md)

```json
{
  "evidence": {
    "factory/clients/README.md": "01446555dc6983f518e81ec30559d51320f2688e244c4483201e135ca66b9919",
    "factory/clients/harness_execution.py": "bbe69dec3f119782626cf3e06abd427ceaa6e7ba3146130e78de64ac0ba759c4",
    "factory/test_harness_execution.py": "dcfd5356de193fb050460ccf8b34bd287ba38b8bcae2d68d92e711fb6c06ef62",
    "replays/harness-turns/component.py": "267d958362156cb6985440980fcb60055a4db917a45f4b9a3e65db7f6f3bfe7d",
    "restructure.md": "af1172ad57f5f252b01aed2b5eac4ee526ae98a7c1b3d8cf5e85f638e8bd90bb"
  },
  "id": "harness-rehearsal",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "Start, resume, stop, compact and recover a turn for the clients that have each ability. A missing, damaged or changed session never becomes a new conversation, and a lost turn is never sent twice. Only stand-ins can be reached. The loops start live turns as before.",
  "title": "Rehearse agent turns through the plugin catalog with stand-ins"
}
```
