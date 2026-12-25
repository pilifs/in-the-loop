# Keep the source of results found outside the job queue

The keeper can skip a build check because a different Git head holds the result. The saved look now identifies the receipt. The comparison skips an unverifiable receipt without discarding the other observations or stopping later looks.

- [queue_keeping.py](../../../../factory/briefs/queue_keeping.py)
- [dark_queue.py](../../../../factory/services/dark_queue.py)
- [test_dark_jobs.py](../../../../factory/test_dark_jobs.py)
- [test_dark_queue.py](../../../../factory/test_dark_queue.py)

```json
{
  "evidence": {
    "factory/briefs/queue_keeping.py": "679df6939b2240e7bd18fa0ac0db2292f8604cbb9b215114dfe62addd75c46f4",
    "factory/services/dark_queue.py": "739dff33f8e27e19d8b344cb5d78c5e34f938fceda2cabb4116b382ed076db0f",
    "factory/test_dark_jobs.py": "9d4ed9648f9c08a30f61bcec898d238ccf344f9499b39239320c48754c583a29",
    "factory/test_dark_queue.py": "f37929338fa4dd7245e9cea108217d82babeb771f8c9f2b23447defbab2ea8cf"
  },
  "id": "keeper-result-heads",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "The keeper can skip a build check because a different Git head holds the result. The saved look now identifies the receipt. The comparison skips an unverifiable receipt without discarding the other observations or stopping later looks.",
  "title": "Keep the source of results found outside the job queue"
}
```
