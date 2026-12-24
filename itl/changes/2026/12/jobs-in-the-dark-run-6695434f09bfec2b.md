# The dark run also decides what the job runner does next

After each look that the job runner had at its queue, itl says which jobs start, on which commit and in which order, and where every other job stands. It gets what the runner saw, finds the queue in Git itself, and keeps its answers in a journal of its own. They are compared with the runner's. It starts nothing. Checked with a real runner in small repositories, with a pass at real size, and with 20 saved passes in the replays. Live passes can only be compared after this has landed.

- [decided.py](../../../../factory/base/decided.py)
- [dark.py](../../../../factory/commands/dark.py)
- [dark-jobs.toml](../../../../factory/services/dark-jobs.toml)
- [dark_box.py](../../../../factory/services/dark_box.py)
- [dark_jobs.py](../../../../factory/services/dark_jobs.py)
- [dark_queue.py](../../../../factory/services/dark_queue.py)
- [dark_run.py](../../../../factory/services/dark_run.py)
- [test_dark_jobs.py](../../../../factory/test_dark_jobs.py)
- [test_dark_queue.py](../../../../factory/test_dark_queue.py)
- [admission_look.py](../../../../jobs/admission_look.py)
- [scheduling.py](../../../../jobs/scheduling.py)
- [setup_permits.py](../../../../jobs/setup_permits.py)
- [component.py](../../../../replays/starts/component.py)

```json
{
  "evidence": {
    "factory/base/decided.py": "6d8263259f8b081f1ddfd316eba14824bd1ff640a25a2b1de3688c6109f66609",
    "factory/commands/dark.py": "7105fcfa40aa689086bd468ef12cf958f037af07f4574730c21fba8ff2054ba5",
    "factory/services/dark-jobs.toml": "f23b4f9a1a9fa3059b9c7a1f3cfd7759521e9bd529405cf222391f8f63d20972",
    "factory/services/dark_box.py": "59ba0f2a6789ae45c756d6e44e62e5940d526e4e80973d88347e901c73dbafe9",
    "factory/services/dark_jobs.py": "a603e7c2033b5d6d66c3c424c0eca7717e189dc2a8198d43cb5385ca35f78c4a",
    "factory/services/dark_queue.py": "5e29ca85d5b78c18fda52441a3d549960c1c20fac2faa16f4556c9630431250f",
    "factory/services/dark_run.py": "4639ede3560d1c19bdbda84edda19e468f7b262f4767be532f546b8b095fadf1",
    "factory/test_dark_jobs.py": "5f326c8e57cf1792cff3fc60b5aa45e51d8217f9b4692cb778e143a1a201366c",
    "factory/test_dark_queue.py": "acbad5537a6423cc0c76768cfc5f78bd299e3a033456440dec7e5d6d062d0706",
    "jobs/admission_look.py": "873d7ec085530f09abd28e32a36a288b2daea27c2b7775666f7e907596b8d160",
    "jobs/scheduling.py": "bf62933f743eddbe6abf8d24007ebdb92b71eb766096481a9e5b3d4c1ceeb900",
    "jobs/setup_permits.py": "51855f764622db9a1b5d2c708682f539eda907be7c3081d7c57f53877d865015",
    "replays/starts/component.py": "528541bc0f8561abae3639be92c7f0cfd416ab1949f7e228a5231d65cb1da832"
  },
  "id": "jobs-in-the-dark-run",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "After each look that the job runner had at its queue, itl says which jobs start, on which commit and in which order, and where every other job stands. It gets what the runner saw, finds the queue in Git itself, and keeps its answers in a journal of its own. They are compared with the runner's. It starts nothing. Checked with a real runner in small repositories, with a pass at real size, and with 20 saved passes in the replays. Live passes can only be compared after this has landed.",
  "title": "The dark run also decides what the job runner does next"
}
```
