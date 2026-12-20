# Start each agent loop with its own event context

Remove ambient event settings at both launcher boundaries, including forks, summaries and compactions. Only explicitly selected wrappers receive the new leg binding. Keep the invocation marker in runtime or private scratch storage.

- [feature-loop.sh](../../../../llm-dlc/tools/feature-loop.sh)
- [single_run.py](../../../../llm-dlc/tools/single_run.py)
- [test_feature_loop.py](../../../../llm-dlc/tools/test_feature_loop.py)
- [test_single_run.py](../../../../llm-dlc/tools/test_single_run.py)

```json
{
  "evidence": {
    "llm-dlc/tools/feature-loop.sh": "eb0c80436c20f80296c5caed5fbbd0d4942b52fe96abfb0b35aebfdb6777e000",
    "llm-dlc/tools/single_run.py": "a52a0e32427f5954193285963912d9ab5eaed5b0fc6de1a29b3296d44fc78e16",
    "llm-dlc/tools/test_feature_loop.py": "ad43d7d9f38f57e59ec23dee924fb282bf8fe2b3c2ce85ef744eab7562147f94",
    "llm-dlc/tools/test_single_run.py": "d5d274ed38d0ec34315c5b9449695420367bb9ffa17f83d20f49ea1b76cdf525"
  },
  "id": "event-launch-context",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "Remove ambient event settings at both launcher boundaries, including forks, summaries and compactions. Only explicitly selected wrappers receive the new leg binding. Keep the invocation marker in runtime or private scratch storage.",
  "title": "Start each agent loop with its own event context"
}
```
