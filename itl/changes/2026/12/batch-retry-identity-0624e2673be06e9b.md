# Keep source pins and work identities together on a batch retry

Resubmission preserves a pinned source and checks both definitions against the batch registration before publication. Different work goes through a changed manifest. Historical retries remain available to readers.

- [batch.py](../../../../jobs/batch.py)
- [pipeline.py](../../../../jobs/pipeline.py)
- [test_batch.py](../../../../jobs/test_batch.py)

```json
{
  "evidence": {
    "jobs/batch.py": "3e8dedd772083a7def028cb1943a83b2b833b4f83e64ed94600310fbf7ff22de",
    "jobs/pipeline.py": "8286e7a71c3bc13fd55eefdf842d01adea73209b067816a82ea9074012a02c9e",
    "jobs/test_batch.py": "1720f35f92198d003d7efccb8339c217f423b380a90bf54d17280409bdfae12a"
  },
  "id": "batch-retry-identity",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "Resubmission preserves a pinned source and checks both definitions against the batch registration before publication. Different work goes through a changed manifest. Historical retries remain available to readers.",
  "title": "Keep source pins and work identities together on a batch retry"
}
```
