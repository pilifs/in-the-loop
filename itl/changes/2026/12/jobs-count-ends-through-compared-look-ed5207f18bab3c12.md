# Count job ends through the last compared queue pass

An older status can leave comparison several passes behind the journal. Credit each reply to a start in the pass that recorded it so later completions and jobs found at work cannot inflate the count. Queue selection and execution are unchanged.

- [dark_queue.py](../../../../factory/services/dark_queue.py)
- [test_dark_queue.py](../../../../factory/test_dark_queue.py)

```json
{
  "evidence": {
    "factory/services/dark_queue.py": "5b9eb08325def27498c8eb97d990c07ac3c5d8e47e360d12f2fcfd5b28f96943",
    "factory/test_dark_queue.py": "f2dad273554ba3d662812d0d098f429e613a38a02351e35cf6e5064e5ad9c344"
  },
  "id": "jobs-count-ends-through-compared-look",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "An older status can leave comparison several passes behind the journal. Credit each reply to a start in the pass that recorded it so later completions and jobs found at work cannot inflate the count. Queue selection and execution are unchanged.",
  "title": "Count job ends through the last compared queue pass"
}
```
