# Follow Rust helpers that share a test's name

A test could look like a unit test when it called a same-named helper in another module. The inventory now follows calls in function bodies and tracks individual definitions through recursive calls.

- [README.md](../../../../lib/README.md)
- [cost_inventory.py](../../../../lib/tools/cost_inventory.py)
- [test_cost_inventory.py](../../../../lib/tools/test_cost_inventory.py)
- [test_cost_view_inputs.py](../../../../lib/tools/test_cost_view_inputs.py)

```json
{
  "evidence": {
    "lib/README.md": "55792c4f60920a24a6e743634ea0cbcb781e5b549674e44343eb0846e4425883",
    "lib/tools/cost_inventory.py": "11b8f1af9fcca0b8ac084588bc67872b4e16c9b763ae6cb862788af0ab9ed9db",
    "lib/tools/test_cost_inventory.py": "d839e922aea3ee600da5f8cc9e2959ba49a27ec064267116789a0f539d22341e",
    "lib/tools/test_cost_view_inputs.py": "cdfb10278e253ada31fc85a50a82c3d8c05cbe4ec6cd5c87b24f516f8235a5bf"
  },
  "id": "test-inventory-rust-helpers",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "A test could look like a unit test when it called a same-named helper in another module. The inventory now follows calls in function bodies and tracks individual definitions through recursive calls.",
  "title": "Follow Rust helpers that share a test's name"
}
```
