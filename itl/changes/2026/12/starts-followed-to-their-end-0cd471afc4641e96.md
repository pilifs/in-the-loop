# The dark run follows each started job to its end

itl keeps its own list of the jobs at work: those that it would have started, until the record of their attempt and the runner both say that they are over. At every look that the runner saves, this list is compared with the runner's own. The journal says how each start ended and in which attempt. An attempt belongs to a start only if the same runner began it, on the same commit. The runner's saved looks now name all attempts that ended since the last saved one, instead of the last fifty. Nothing is started by itl.

- [decided.py](../../../../factory/base/decided.py)
- [dark.py](../../../../factory/commands/dark.py)
- [dark-jobs.toml](../../../../factory/services/dark-jobs.toml)
- [dark_jobs.py](../../../../factory/services/dark_jobs.py)
- [dark_queue.py](../../../../factory/services/dark_queue.py)
- [test_dark_jobs.py](../../../../factory/test_dark_jobs.py)
- [test_dark_queue.py](../../../../factory/test_dark_queue.py)
- [admission_look.py](../../../../jobs/admission_look.py)
- [test_pipeline.py](../../../../verification/test_pipeline.py)

```json
{
  "evidence": {
    "factory/base/decided.py": "f812af6b4365d811637389ad0c4b84a189e762f0cabc6c6d7ba6d69977c4fa72",
    "factory/commands/dark.py": "f8cabebf6495d5869fae7a5977b3a370bb0044c983275ff945fa9d993f28672a",
    "factory/services/dark-jobs.toml": "46935869ccde5e2c77114b218b615fe9cff937974bca6dd965b41d709a5f7a6e",
    "factory/services/dark_jobs.py": "ff0802eb277b32f2735cc7763e19a29c2186857f1f3cb68c4ea483764cb074cb",
    "factory/services/dark_queue.py": "fb500830ac2629a53cf06d079d4aefd7bf8b82e27057186f37ab2ba6b893c4e0",
    "factory/test_dark_jobs.py": "83f2c8f77cce8e76b106dcc681ba0c775f3fc66e0a4d1127b9e9097a05a9b2d4",
    "factory/test_dark_queue.py": "a24bc442bfd651eaa6938a66ea615e54c7ce6f26add7efd7826b5f5c78ae47e9",
    "jobs/admission_look.py": "271dbffc0f91f1e37cba8642642b5811c915f0a43a0f057c7936f4fc1ed9e327",
    "verification/test_pipeline.py": "62eca6f94ae4ad7631877abd73587f2c9d8829f5090a9e4313607c8550828ad8"
  },
  "id": "starts-followed-to-their-end",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "itl keeps its own list of the jobs at work: those that it would have started, until the record of their attempt and the runner both say that they are over. At every look that the runner saves, this list is compared with the runner's own. The journal says how each start ended and in which attempt. An attempt belongs to a start only if the same runner began it, on the same commit. The runner's saved looks now name all attempts that ended since the last saved one, instead of the last fifty. Nothing is started by itl.",
  "title": "The dark run follows each started job to its end"
}
```
