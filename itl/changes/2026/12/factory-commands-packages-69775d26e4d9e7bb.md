# Load the moved modules directly in factory commands

A checkout with a writer line asks for maintenance health. That path failed while the old writer_maintenance module was absent. Load the package names for all moved command dependencies. The regression sets a writer ref and checks that an absent heartbeat reports unknown without a legacy import or a new ledger.

- [changes.py](../../../../factory/commands/changes.py)
- [queue.py](../../../../factory/commands/queue.py)
- [runs.py](../../../../factory/commands/runs.py)
- [test_commands.py](../../../../factory/test_commands.py)

```json
{
  "evidence": {
    "factory/commands/changes.py": "d5ecb8e798aa2e94827022e0c48a8dd5f09378e60f4dc99f324d070aca7603d7",
    "factory/commands/queue.py": "5dc60b8b97337b9150c1e1ff4fd3a8668eb1421798b2f594e7c80484c6efe239",
    "factory/commands/runs.py": "71207fd3324d9f27e94beaa897d3e371859c92083bebb2773743c67221917577",
    "factory/test_commands.py": "1462dbd9826ccd410a3c8a99f727cfada09256557f836af8e78e71be53285a11"
  },
  "id": "factory-commands-packages",
  "kind": "regression",
  "schema": "itl-change/v1",
  "scope": "A checkout with a writer line asks for maintenance health. That path failed while the old writer_maintenance module was absent. Load the package names for all moved command dependencies. The regression sets a writer ref and checks that an absent heartbeat reports unknown without a legacy import or a new ledger.",
  "title": "Load the moved modules directly in factory commands"
}
```
