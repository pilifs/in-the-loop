# Keep simulated queue tests inside their disposable checkout

The fixture supplies its own empty queue and refuses any call to the host pipeline. The independent job view tests still exercise a populated repository.

- [test_queue_kinds.py](../../../../llm-dlc/tools/test_queue_kinds.py)

```json
{
  "evidence": {
    "llm-dlc/tools/test_queue_kinds.py": "74a06777884e8f3edb530e0d7cf0ef4eeb6fc3fb0adc1536f21d74cfdf9e0391"
  },
  "id": "isolated-queue-fixture",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "The fixture supplies its own empty queue and refuses any call to the host pipeline. The independent job view tests still exercise a populated repository.",
  "title": "Keep simulated queue tests inside their disposable checkout"
}
```
