# Keep Python worker and language limits through Factory checks

Workers can use the shared runner's Python worker limit in either Factory command. The preview and receipt readers show that limit separately from scope and outcomes. A Python-only change check leaves Rust verification explicit. The combined series recorded a five-worker limit and kept the saved replay selection.

- [changes.py](../../../../factory/commands/changes.py)
- [tests.py](../../../../factory/commands/tests.py)
- [named_tests.py](../../../../lib/tools/named_tests.py)
- [quick_tests.py](../../../../lib/tools/quick_tests.py)
- [test_costs.py](../../../../lib/tools/test_costs.py)
- [test_handoff_evidence.py](../../../../lib/tools/test_handoff_evidence.py)
- [test_quick_draw.py](../../../../lib/tools/test_quick_draw.py)
- [test_quick_only.py](../../../../lib/tools/test_quick_only.py)
- [pairs-adoption-results.md](../../../../llm-dlc/loops/pairs-adoption-results.md)
- [Previous change](../../2026/12/pairs-quick-evidence-9cf5d86eb52915a9.md)

```json
{
  "brief": "pairs-adoption",
  "evidence": {
    "factory/commands/changes.py": "56d15fa9b7b66370f7856ab33939f50e450a12977900a39ac425e7b8ad1692a1",
    "factory/commands/tests.py": "e7d1280399307ee7e8a53ee0c9b66853281c9eba494ee989e0e9e6d742cf48f4",
    "lib/tools/named_tests.py": "56001426a0ca216bf06d0eb3624c7ed7fda41cb7d497aa675c8a73efaad428b3",
    "lib/tools/quick_tests.py": "6f5eb30878b2cbbe83da726e25a09b74d9dd67841bca8a02155061901cd0f1f5",
    "lib/tools/test_costs.py": "87dcedb3b97835670a0b91b3db0083f37df937d0691028bd9f4267a0a5488260",
    "lib/tools/test_handoff_evidence.py": "aecf709a8741348c6ab67bc55678459e09e3c6d633f51f04e62ebaf4082cf38f",
    "lib/tools/test_quick_draw.py": "972017e70b328d41c436932f884bafbd8acb2e08d6cf36e7d65cd9fb15b44d60",
    "lib/tools/test_quick_only.py": "13af64134e5455b3c8e392456a9c88a97c55adf58cbccd7e2e091b24d63aac3f",
    "llm-dlc/loops/pairs-adoption-results.md": "d68bf7b0d4101238b5cd9070479c8b88d41e88362ac480af4b682f0fdd0b86ce"
  },
  "id": "pairs-quick-evidence",
  "kind": "capability",
  "previous": "itl/changes/2026/12/pairs-quick-evidence-9cf5d86eb52915a9.md",
  "schema": "itl-change/v1",
  "scope": "Workers can use the shared runner's Python worker limit in either Factory command. The preview and receipt readers show that limit separately from scope and outcomes. A Python-only change check leaves Rust verification explicit. The combined series recorded a five-worker limit and kept the saved replay selection.",
  "title": "Keep Python worker and language limits through Factory checks"
}
```
