# Publish collected outputs as whole files

An interruption while installing an output leaves the previous file intact so the next collection can retry. Existing executable permissions survive and a local symlink remains a conflict.

- [pipeline.py](../../../../jobs/pipeline.py)
- [test_view.py](../../../../jobs/test_view.py)

```json
{
  "evidence": {
    "jobs/pipeline.py": "611eec32985147197e5cc319ec3429311d75588ef81f3c201db850bbe28c7827",
    "jobs/test_view.py": "f1903f30cd16555107d32a10a98bb34fb42d9d1376bc9f4dac1390e4c5f5fa81"
  },
  "id": "collected-output-retry",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "An interruption while installing an output leaves the previous file intact so the next collection can retry. Existing executable permissions survive and a local symlink remains a conflict.",
  "title": "Publish collected outputs as whole files"
}
```
