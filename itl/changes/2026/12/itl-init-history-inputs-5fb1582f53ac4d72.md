# Validate project inputs before adding history questions

Moving basic setup out of Python left itl init --history checking only the top level of project.toml. A fixture without its required pin, a malformed pin or an invalid named input could leave new shared questions in an invalid project. History setup now checks each declared source before writing any questions. Ordinary setup still works without Python.

- [itl_catalog.py](../../../../engine/python/itl_catalog.py)
- [test_catalog.py](../../../../engine/python/test_catalog.py)

```json
{
  "evidence": {
    "engine/python/itl_catalog.py": "a4a21cd8e867321d87e156dfa32e26d6dbe84aa9230914e6e6c1a7bba720458a",
    "engine/python/test_catalog.py": "19c3ab93ec46e4f82c32164c9b55d4a80ba5ac0ea2e4c9c0e90fdc89ffddb62d"
  },
  "id": "itl-init-history-inputs",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "Moving basic setup out of Python left itl init --history checking only the top level of project.toml. A fixture without its required pin, a malformed pin or an invalid named input could leave new shared questions in an invalid project. History setup now checks each declared source before writing any questions. Ordinary setup still works without Python.",
  "title": "Validate project inputs before adding history questions"
}
```
