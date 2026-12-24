# Remember which jobs still had claims when the runner scanned

A cancelled worker leaves the running list before releasing its claim. Two scans could produce identical shadow inputs and different queues. Save the IDs the runner already read so the comparison keeps those jobs out until a later scan sees them released.

- [dark_jobs.py](../../../../factory/services/dark_jobs.py)
- [admission_look.py](../../../../jobs/admission_look.py)
- [pipeline.py](../../../../jobs/pipeline.py)
- [made-up-cancelled-claim.json](../../../../replays/starts/made-up-cancelled-claim.json)
- [test_pipeline.py](../../../../verification/test_pipeline.py)

```json
{
  "evidence": {
    "factory/services/dark_jobs.py": "99ad2b5ed8fcd9960fa4eb996314dc9691f5082c2879a5b163006410a042eaab",
    "jobs/admission_look.py": "186f8e390e9471a21fe4e6eec26756e54a2d96dd7f2139b670b414a0a5a37352",
    "jobs/pipeline.py": "940af78ee48c351ea33d26facfbb101897ef1ed5ce3bd55fb33fe7e76c997e6a",
    "replays/starts/made-up-cancelled-claim.json": "9850fc3476c21358140147e2a9d16d35f1883c9486a7c6c161bb113b9f95346a",
    "verification/test_pipeline.py": "4103a644ecf8b6833f83b625f73a444649a3057c53ec9633bae28c6fd2ae1dff"
  },
  "id": "runner-scan-claims",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "A cancelled worker leaves the running list before releasing its claim. Two scans could produce identical shadow inputs and different queues. Save the IDs the runner already read so the comparison keeps those jobs out until a later scan sees them released.",
  "title": "Remember which jobs still had claims when the runner scanned"
}
```
