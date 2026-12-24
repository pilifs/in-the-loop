# Reuse verified source analysis when registering tests

Factory test registration checks the current source text and any dependencies before reusing file analysis. Timing evidence, tier decisions and lint stay fresh. The pinned comparison reader checks Git object identities and repairs interrupted input copies in a single private tree.

- [README.md](../../../../factory/README.md)
- [tests.py](../../../../factory/commands/tests.py)
- [test_commands.py](../../../../factory/test_commands.py)
- [test_older_tools.py](../../../../factory/test_older_tools.py)
- [README.md](../../../../lib/README.md)
- [cost_inventory.py](../../../../lib/tools/cost_inventory.py)
- [cost_view.py](../../../../lib/tools/cost_view.py)
- [cost_view_tree.py](../../../../lib/tools/cost_view_tree.py)
- [test_cost_view.py](../../../../lib/tools/test_cost_view.py)
- [test_cost_view_tree.py](../../../../lib/tools/test_cost_view_tree.py)
- [test_cost_view_working.py](../../../../lib/tools/test_cost_view_working.py)
- [test_costs.py](../../../../lib/tools/test_costs.py)
- [Previous change](../../2026/12/test-inventory-view-5ef5d9f9a6a7cc48.md)

```json
{
  "evidence": {
    "factory/README.md": "99d5c4101d9f51fc2b64991405f20f21d7ddb5e818b557d5030ad0b6b8427583",
    "factory/commands/tests.py": "c61f91372f78177784691659db92f5da134d7a9bff27764789fefef92e4793d6",
    "factory/test_commands.py": "1857d7ec0712560c44dade6a4739f4630919c57ddaa826718180db1cbd962bc1",
    "factory/test_older_tools.py": "0d256ebccdd8afb6f01775579b4d47def00f1e50c173331e0d3e96c6c1522676",
    "lib/README.md": "127bad2dcaa1c52c254150774dd544302068edb44bef395b19084725f045c649",
    "lib/tools/cost_inventory.py": "caa14c543fc044f5cd9ed5dea4cf99f4a3ed28d65d4244a97f1f0b87c539e4e4",
    "lib/tools/cost_view.py": "938b736d237a259ddc9bbcc786c0b0b9a2b617011c45bcdc95c925c453dd11da",
    "lib/tools/cost_view_tree.py": "cd9e521985b484392e48772812c8b737393591b107b1dd69db4579ee806f0935",
    "lib/tools/test_cost_view.py": "b5bb9891b2c6f2d5d14743b839f18189fb9d9532fee4277205c6863d4c1c8c4c",
    "lib/tools/test_cost_view_tree.py": "40e39222d93eab1d9db26dbe63df5e15dd9d754679a5d16789dbeb170d5308ce",
    "lib/tools/test_cost_view_working.py": "7464badeebd4059ca38463eeb8763931ba45bd875e868e0c3c2f255d0774b857",
    "lib/tools/test_costs.py": "9cea3efea6c33bff9e1013f615ea5ab1ec6976f6a4d08c953c2205f8576bd51f"
  },
  "id": "test-inventory-view",
  "kind": "capability",
  "previous": "itl/changes/2026/12/test-inventory-view-5ef5d9f9a6a7cc48.md",
  "schema": "itl-change/v1",
  "scope": "Factory test registration checks the current source text and any dependencies before reusing file analysis. Timing evidence, tier decisions and lint stay fresh. The pinned comparison reader checks Git object identities and repairs interrupted input copies in a single private tree.",
  "title": "Reuse verified source analysis when registering tests"
}
```
