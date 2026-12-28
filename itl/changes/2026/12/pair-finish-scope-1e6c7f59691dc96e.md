# Let pairs finish independently of background statistics

Only the integration service owns the metrics delivery. Both editor seats can finish after the remaining follow-ups settle on the incoming revision and its merge. Operators retain the full ledger.

- [changes.py](../../../../factory/commands/changes.py)
- [writer_ledger.py](../../../../factory/landing/writer_ledger.py)
- [pair_finish.py](../../../../factory/services/pair_finish.py)
- [test_commands.py](../../../../factory/test_commands.py)
- [test_pair_finish.py](../../../../factory/test_pair_finish.py)

```json
{
  "evidence": {
    "factory/commands/changes.py": "4b47444315f53fc852014b2312fc45e4b4aeb41aa9cb467263ffd4f77c079c25",
    "factory/landing/writer_ledger.py": "aaf348cc22db8a24a5a551fba8897f68bfdcb417c3e0198f5d1761a04d936e37",
    "factory/services/pair_finish.py": "2ee944747d8d3c6c7f98314d83a3a50e47144d947166e43460b5bb78a327ef41",
    "factory/test_commands.py": "17ee738adb576c6be89645f2c5e233b9f001ce95ef831caf2ec1287e5a75adff",
    "factory/test_pair_finish.py": "aa2f5c9f94d856978655e82ccf12ffc2bed030c36881e89fa33007eabc96696e"
  },
  "id": "pair-finish-scope",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "Only the integration service owns the metrics delivery. Both editor seats can finish after the remaining follow-ups settle on the incoming revision and its merge. Operators retain the full ledger.",
  "title": "Let pairs finish independently of background statistics"
}
```
