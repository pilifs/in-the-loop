# Wait for all four proof landings before selecting the checker

The 61 historical reruns had no source revision and would have built their checker from older job commits even if scheduled much later. Wait for the four completed domain records and use the first common tree containing the submitted jobs and the landed changes. Keep the existing jobs at priority −1. No proof run was started.

- [brief_record.py](../../../../factory/base/brief_record.py)
- [durable_brief.py](../../../../factory/briefs/durable_brief.py)
- [brief_source.py](../../../../jobs/brief_source.py)
- [pipeline.py](../../../../jobs/pipeline.py)
- [test_batch.py](../../../../jobs/test_batch.py)
- [test_view.py](../../../../jobs/test_view.py)
- [batch.json](../../../../verification/experiments/older-proofs-again/batch.json)
- [beside.json](../../../../verification/experiments/older-proofs-again/beside.json)

```json
{
  "evidence": {
    "factory/base/brief_record.py": "df02ea6230fbb14fd145f0934768c9430e02d44f5b4ca32f76cec62b6d03ec11",
    "factory/briefs/durable_brief.py": "e9db945068fe87be4af54ca182501e5fa329ac244789fbdf5db7f50dfc8965c9",
    "jobs/brief_source.py": "004f22ba416ec1c30e30a5c7d7c1f939c881bbd7d1f43e0347eb870388626f71",
    "jobs/pipeline.py": "28819580f5285e0e884f40fe034489518be5f08762af6011b873a708f45eb554",
    "jobs/test_batch.py": "4b4a902592c1ae1bfd159bdd6fc281912eec6f6d0f8fe43bc8c9d0cca8ed72e6",
    "jobs/test_view.py": "d2e861f93ce95ad74a94695fa526960ba96cf0dad80ecf23468cf083223aaea8",
    "verification/experiments/older-proofs-again/batch.json": "7fca178ee9a0c84ed20e390897b362c77e74d66a9638715384d51c8bb3650463",
    "verification/experiments/older-proofs-again/beside.json": "0c0ccb1176b04c08f925e6b368c4fe68048b6526b07719e0be0ca702374e01d0"
  },
  "id": "checker-after-domain-landings",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "The 61 historical reruns had no source revision and would have built their checker from older job commits even if scheduled much later. Wait for the four completed domain records and use the first common tree containing the submitted jobs and the landed changes. Keep the existing jobs at priority −1. No proof run was started.",
  "title": "Wait for all four proof landings before selecting the checker"
}
```
