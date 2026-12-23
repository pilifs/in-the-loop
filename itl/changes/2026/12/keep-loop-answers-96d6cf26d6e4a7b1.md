# Keep an interrupted observation from swallowing the next question

Separate unfinished event lines under the existing conductor lock. A stop, a verdict and its decision receipt survive failed assessment or attribution work. The command releases its lock before writing the optional row.

- [conductor.py](../../../../factory/briefs/conductor.py)
- [single_run.py](../../../../factory/briefs/single_run.py)
- [costs.json](../../../../lib/tests/costs.json)
- [test_conductor.py](../../../../llm-dlc/tools/test_conductor.py)
- [test_single_run.py](../../../../llm-dlc/tools/test_single_run.py)

```json
{
  "evidence": {
    "factory/briefs/conductor.py": "7b4b5e6fff840b84c7582fd9130f9e9f46ed0a36cca8a94c841f60f57f7537fe",
    "factory/briefs/single_run.py": "cd853310e4e833bccc74cef5317432f7fecbd5df817898847abecd8820ce11cf",
    "lib/tests/costs.json": "720cf5d783c80c820a1b70a414f218b335d21e2458359fb307db6f1feaa8b374",
    "llm-dlc/tools/test_conductor.py": "a6f27558890e5b9517598e9d429b5ad844c0fa408ec0176db83c74e6fc2169b2",
    "llm-dlc/tools/test_single_run.py": "0a24d0c8bd6a5347994abd34e3b5f4144842c6e382e2eb7637716b39b8f8bfda"
  },
  "id": "keep-loop-answers",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "Separate unfinished event lines under the existing conductor lock. A stop, a verdict and its decision receipt survive failed assessment or attribution work. The command releases its lock before writing the optional row.",
  "title": "Keep an interrupted observation from swallowing the next question"
}
```
