# Keep the keeper's local observation when a resolver finishes

At c55c237be927 the shadow proposed starting one extra job because a finished result obscured the local check. Keep a null local answer distinct from waiting on storage and from a missing observation. An unread prerequisite stays on the comparison for that look alone. Job journal format 4 replays the saved looks without changing the real queue.

- [README.md](../../../../factory/README.md)
- [dark-jobs.toml](../../../../factory/services/dark-jobs.toml)
- [dark_jobs.py](../../../../factory/services/dark_jobs.py)
- [dark_queue.py](../../../../factory/services/dark_queue.py)
- [test_dark_jobs.py](../../../../factory/test_dark_jobs.py)
- [test_dark_queue.py](../../../../factory/test_dark_queue.py)
- [costs.json](../../../../lib/tests/costs.json)
- [9ae0caaa9c.json](../../../../replays/keeper/9ae0caaa9c.json)
- [made-up-local-satisfied.json](../../../../replays/keeper/made-up-local-satisfied.json)
- [made-up-local-waiting.json](../../../../replays/keeper/made-up-local-waiting.json)
- [made-up-unread.json](../../../../replays/keeper/made-up-unread.json)

```json
{
  "evidence": {
    "factory/README.md": "8259483b92e020130e98dbd1e7c70834beb4c172e4eb03800def84ce50b57e83",
    "factory/services/dark-jobs.toml": "5edeee9e5b4e7ac59238b6b0b6f884d09ae8bb78c2be2d3b780ea43d8625c300",
    "factory/services/dark_jobs.py": "baae008b4e4e1e422e711b61ded00ce7bac74b0efb8c89c0c9a205da37d6edab",
    "factory/services/dark_queue.py": "b148a9845b89ff4d20b0f1680733f287d4003dfcb223c24d952351789c944106",
    "factory/test_dark_jobs.py": "0c055cc7aeb762f3e459753cce071419bd08cfd6f66cab518582080cdab7de8a",
    "factory/test_dark_queue.py": "43644f34bf809723d145878e85ab856ce088c1712ed1f42b5984b5dbd503557f",
    "lib/tests/costs.json": "19c911652060e104c8f1d3de1487afeef872ed28953a43eb3bf08fe345983e19",
    "replays/keeper/9ae0caaa9c.json": "c31e20f0d16451e6fc7fb8eff7b834477ee64ed97da0debc988bd8f1d0d3b590",
    "replays/keeper/made-up-local-satisfied.json": "fc110c93b73c3dd438621f42af3db698ff7d9bb6595af2bcc909e9c0c24d6d5b",
    "replays/keeper/made-up-local-waiting.json": "b1ce2b9c749e3fba3f0d3eda7190c71e49acdcf453b4477a1990fc856b13f22b",
    "replays/keeper/made-up-unread.json": "6d2731ff182ccf53b1454aaa2a8cccdb1f7837d56c360bc4ec2fe284c9abc7dc"
  },
  "id": "keeper-local-readiness",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "At c55c237be927 the shadow proposed starting one extra job because a finished result obscured the local check. Keep a null local answer distinct from waiting on storage and from a missing observation. An unread prerequisite stays on the comparison for that look alone. Job journal format 4 replays the saved looks without changing the real queue.",
  "title": "Keep the keeper's local observation when a resolver finishes"
}
```
