# Wake the runner after a worker releases its claim

Wake a scheduling pass when normal or failed workers finish. Bound the wait by the monotonic memory-check deadline so an early completion cannot postpone pressure relief. Join workers that are still releasing claims before shutdown. Keep reservation and step clock rules intact.

- [pipeline.py](../../../../jobs/pipeline.py)
- [capacity_versions.py](../../../../llm-dlc/tools/loop_review/capacity_versions.py)
- [test_pipeline.py](../../../../verification/test_pipeline.py)

```json
{
  "evidence": {
    "jobs/pipeline.py": "4a6899fdaf501c66fd9fd17a749a64877b7955eccf6647ed335d08422a0c91c1",
    "llm-dlc/tools/loop_review/capacity_versions.py": "e140c983f1ae019e7221a3dbf486479d6dc9ce13915ecc993b748ff95a82dc2f",
    "verification/test_pipeline.py": "7ab36b1a12cc8a13209e90f548df002a4341f4149c2a3ee22ef4fc104c919adb"
  },
  "id": "runner-release-wakeup",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "Wake a scheduling pass when normal or failed workers finish. Bound the wait by the monotonic memory-check deadline so an early completion cannot postpone pressure relief. Join workers that are still releasing claims before shutdown. Keep reservation and step clock rules intact.",
  "title": "Wake the runner after a worker releases its claim"
}
```
