# Withhold recognition for unbound workload code

A loadable workload with a test module name can fall outside the receipt inventory. Withhold the source match for that revision and limit command exclusions to simple definitions and recognized literal options.

- [capacity_versions.py](../../../../llm-dlc/tools/loop_review/capacity_versions.py)
- [runner_inventory.py](../../../../llm-dlc/tools/loop_review/runner_inventory.py)
- [test_loop_inventory.py](../../../../llm-dlc/tools/test_loop_inventory.py)

```json
{
  "brief": "getintheloop-north-star-2",
  "evidence": {
    "llm-dlc/tools/loop_review/capacity_versions.py": "6adc54ff8f9a3f84d54fcf7dd6a90c939ac07d8f814286f25fecb7a051d92fd3",
    "llm-dlc/tools/loop_review/runner_inventory.py": "7098a9b1ac78514034db28d6ce84b5c811c400bfd4f87b315d89ad91aa5506f0",
    "llm-dlc/tools/test_loop_inventory.py": "1406dcd5fc5271b051653a668565e1c88f0d89773359f71eb276bf4d7c9c2b05"
  },
  "id": "runner-inventory-coverage",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "A loadable workload with a test module name can fall outside the receipt inventory. Withhold the source match for that revision and limit command exclusions to simple definitions and recognized literal options.",
  "title": "Withhold recognition for unbound workload code"
}
```
