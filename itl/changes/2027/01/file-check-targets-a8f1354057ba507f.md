# Check guide links and retired names as script targets

python3 factory scripts run guides and retired ask exactly what change check asks about links and retired names, without its tests. Both routes read one definition. These checks of the files here can't replace one of the five checks that a checkpoint needs, can't join them in a group and can't publish.

- [changes.py](../../../../factory/commands/changes.py)
- [scripts.py](../../../../factory/commands/scripts.py)
- [file_checks.py](../../../../factory/services/file_checks.py)
- [test_scripts.py](../../../../factory/test_scripts.py)
- [script_targets.py](../../../../lib/tools/script_targets.py)
- [toolchains.toml](../../../../toolchains.toml)

```json
{
  "evidence": {
    "factory/commands/changes.py": "56ae04af49999413fcbae43d5b9b234f0b4202a79fff48e52c475e2a82551210",
    "factory/commands/scripts.py": "51df90ab3391b01bf1571f9c40d549dc67097c79d76949aa825b3428d819c82c",
    "factory/services/file_checks.py": "8ee943b1d45e34eb8485d261776da49417121eb3510b83043c3a260dcede69f3",
    "factory/test_scripts.py": "82c33eccf0c8546fc02fa1adab822d44700d677c2dbbc33dc1da9a4933c22057",
    "lib/tools/script_targets.py": "c021448dd55f9b11c73493f685dd806e5724d7ae31710cefc0ae4a21dba26d20",
    "toolchains.toml": "57186d22e3852d70b204dc9bc5f793935498ee6d472edfa32bc7d744bd1367bc"
  },
  "id": "file-check-targets",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "python3 factory scripts run guides and retired ask exactly what change check asks about links and retired names, without its tests. Both routes read one definition. These checks of the files here can't replace one of the five checks that a checkpoint needs, can't join them in a group and can't publish.",
  "title": "Check guide links and retired names as script targets"
}
```
