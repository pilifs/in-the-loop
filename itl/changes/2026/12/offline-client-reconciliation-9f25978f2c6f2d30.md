# Recover interrupted offline worker completions without resending

OpenCode and Pi wait for the host to record the exact attempt before accepting a prompt or compaction. Failed startup leaves the prior session usable. A matching private receipt can repair a lost completion without a client. Uncertain delivery remains blocked.

- [managed_worker.py](../../../../factory/clients/managed_worker.py)
- [trial_transport.py](../../../../factory/clients/trial_transport.py)
- [harness_trial.py](../../../../factory/harness_trial.py)
- [test_managed_worker.py](../../../../llm-dlc/tools/test_managed_worker.py)

```json
{
  "evidence": {
    "factory/clients/managed_worker.py": "84cafff0a50d6c8f359ee411f22d5424017beed9378af647b31bf8a5baaa74d9",
    "factory/clients/trial_transport.py": "8a4bfaa1f700711b581f1e3d6ec4df54c9ae1b311d674a2d57e592271e98a744",
    "factory/harness_trial.py": "490c5b71a8386a750577cb947eca4a38a807acce5a4d77eb9ae0e787468eecea",
    "llm-dlc/tools/test_managed_worker.py": "2af1c2eff90319be12b751dd8e3097c0bf4b4dfeb910da113ec7675f2be53b23"
  },
  "id": "offline-client-reconciliation",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "OpenCode and Pi wait for the host to record the exact attempt before accepting a prompt or compaction. Failed startup leaves the prior session usable. A matching private receipt can repair a lost completion without a client. Uncertain delivery remains blocked.",
  "title": "Recover interrupted offline worker completions without resending"
}
```
