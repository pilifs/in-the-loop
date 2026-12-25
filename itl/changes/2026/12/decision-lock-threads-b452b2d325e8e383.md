# Keep the repository lock and pending decisions on their owning thread

Nested calls on one thread share an operation. A command on another thread takes its own lock, so it cannot enter during a write or append a decision to another command’s queue.

- [sync.py](../../../../factory/older/sync.py)
- [test_decision_commit.py](../../../../llm-dlc/tools/test_decision_commit.py)
- [test_performance.py](../../../../llm-dlc/tools/test_performance.py)

```json
{
  "evidence": {
    "factory/older/sync.py": "cc219a1c743ea37671b8f8b00361c5bed8a7ddc55b13f7ad78af61a8318104c5",
    "llm-dlc/tools/test_decision_commit.py": "79d4d641eb615ee0c84eadd6d0663001f4a1e6509d02fe8382aba3881c3b9b80",
    "llm-dlc/tools/test_performance.py": "86d2e8e3712e6e76b942b823c2b1de53850269a4214cade446d2f79bc00dfa98"
  },
  "id": "decision-lock-threads",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "Nested calls on one thread share an operation. A command on another thread takes its own lock, so it cannot enter during a write or append a decision to another command’s queue.",
  "title": "Keep the repository lock and pending decisions on their owning thread"
}
```
