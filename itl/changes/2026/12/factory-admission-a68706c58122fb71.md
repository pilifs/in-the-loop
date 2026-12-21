# Surface project input refusals to waiting workers

Identify incompatible schedule readers before execution and keep the last matching input refusal available to a worker after runner exit. An optional event records the decision without copying local diagnostics.

- [admission_history.py](../../../../jobs/admission_history.py)
- [pipeline.py](../../../../jobs/pipeline.py)
- [test_view.py](../../../../jobs/test_view.py)

```json
{
  "evidence": {
    "jobs/admission_history.py": "159a701ddc87ad93a42ef6bc09d71b679aad74e9dcae02d56d44fafbc96e3b06",
    "jobs/pipeline.py": "8d8b43c0af35bbbec16dd0f6eb8693c340413d2634b329b4bf5881cc03f4cf9a",
    "jobs/test_view.py": "a203d49cf4ccc689aea1183fb9aba685799faf4c22f2096e6cafb6728bc66e69"
  },
  "id": "factory-admission",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "Identify incompatible schedule readers before execution and keep the last matching input refusal available to a worker after runner exit. An optional event records the decision without copying local diagnostics.",
  "title": "Surface project input refusals to waiting workers"
}
```
