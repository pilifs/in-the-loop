# Keep a restarted run’s evidence separate from its predecessor

A restart binds the queue to the successor before the old run is closed. With missing local records, preserve an unknown predecessor revision and exit time. Use the restart marker even without leg metadata and distinguish an unmeasured run from one with a measured zero cost.

- [brief_records.py](../../../../llm-dlc/tools/brief_records.py)
- [test_durable_brief.py](../../../../llm-dlc/tools/test_durable_brief.py)

```json
{
  "evidence": {
    "llm-dlc/tools/brief_records.py": "a24ca56e0fce427140fb01f22641b7abb7e6abe5121836f36ab67000fb98614f",
    "llm-dlc/tools/test_durable_brief.py": "7ac17668dc985954ba3b0607cd401e52d677f5d0d30b1ad9df083f566c5d7462"
  },
  "id": "restart-reconstruction",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "A restart binds the queue to the successor before the old run is closed. With missing local records, preserve an unknown predecessor revision and exit time. Use the restart marker even without leg metadata and distinguish an unmeasured run from one with a measured zero cost.",
  "title": "Keep a restarted run’s evidence separate from its predecessor"
}
```
