# Compare reusable test analysis with a fresh inventory

A private shadow reader reuses source analysis across pinned Git trees and replays timing evidence each time. It compares exact inventory bytes before saving the view. The writer and test runner still use the original inventory.

- [README.md](../../../../lib/README.md)
- [cost_inventory.py](../../../../lib/tools/cost_inventory.py)
- [cost_view.py](../../../../lib/tools/cost_view.py)
- [cost_view_tree.py](../../../../lib/tools/cost_view_tree.py)
- [test_cost_view.py](../../../../lib/tools/test_cost_view.py)
- [test_cost_view_inputs.py](../../../../lib/tools/test_cost_view_inputs.py)
- [test_cost_view_tree.py](../../../../lib/tools/test_cost_view_tree.py)
- [test_costs.py](../../../../lib/tools/test_costs.py)
- [writer_projections.py](../../../../llm-dlc/tools/writer_projections.py)

```json
{
  "evidence": {
    "lib/README.md": "6c3bf111ab72fe4054b885f8f4a9e243807c2deec458c5e859eea73cd17654b6",
    "lib/tools/cost_inventory.py": "8bd31c697e26cca718ca590bbafff4ffeace4dfdedae935938567d8df75725fb",
    "lib/tools/cost_view.py": "60316a5ec96bb69d32edb86d12e853268261b1504ff7052a3cc7f4707df04e77",
    "lib/tools/cost_view_tree.py": "3eb5f8327e8271954c2a46c0b2f881287b919aa919183f07b26392f973a6882f",
    "lib/tools/test_cost_view.py": "540466ab8b48c4e6543ce71832f8c84826f7a85d7ef0e95554a4317b3ea9f575",
    "lib/tools/test_cost_view_inputs.py": "32a7f82bf53ea11db5c9a235e92974199b83c18c5503a64179d38480a6e8963c",
    "lib/tools/test_cost_view_tree.py": "f4765dc942975c56c72bea4150feea0d1b809baef6697fa4353e66994675ca5a",
    "lib/tools/test_costs.py": "faebb112f9db97dd46129cb7207a76816427c333b36b43d0c4e14bfb4281f542",
    "llm-dlc/tools/writer_projections.py": "b3eafa8154d054b99951e2ed2fcb1c9962644da4d6c20202d0635031c6be3961"
  },
  "id": "test-inventory-view",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "A private shadow reader reuses source analysis across pinned Git trees and replays timing evidence each time. It compares exact inventory bytes before saving the view. The writer and test runner still use the original inventory.",
  "title": "Compare reusable test analysis with a fresh inventory"
}
```
