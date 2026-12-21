# Clarify handover, CPU quota and comparison evidence checks

Distinguish a launch-time compaction request from the provider outcome and report measured throttling without predicting time savings. Keep the warning threshold and scheduling policy. Document caller type checks using prepared inputs, combined manifests and the checks from collection through private review preview.

- [pipeline.py](../../../../jobs/pipeline.py)
- [handover_policy.py](../../../../llm-dlc/tools/handover_policy.py)
- [test_brief_queue.py](../../../../llm-dlc/tools/test_brief_queue.py)
- [test_runner_history.py](../../../../llm-dlc/tools/test_runner_history.py)

```json
{
  "evidence": {
    "jobs/pipeline.py": "32a307cd9cb4a1137e9b536076fbb0438656d97c0a41009671ee71433f04d288",
    "llm-dlc/tools/handover_policy.py": "20922134a8088a92c537a7d9cd4460f68e892f53eb6f3530092761fb48dfe9ce",
    "llm-dlc/tools/test_brief_queue.py": "23668b82e1d84254f07a7bb38fcf9b62006b45e0ef5581f702a624d196f0159a",
    "llm-dlc/tools/test_runner_history.py": "3761c7c6d1e11f4cffedd511cee932b62a8774dc7836db9d22cca42040a30248"
  },
  "id": "boot-u11-guidance",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "Distinguish a launch-time compaction request from the provider outcome and report measured throttling without predicting time savings. Keep the warning threshold and scheduling policy. Document caller type checks using prepared inputs, combined manifests and the checks from collection through private review preview.",
  "title": "Clarify handover, CPU quota and comparison evidence checks"
}
```
