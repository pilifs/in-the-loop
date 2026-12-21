# Distinguish a batch request from the files it wrote

An opt-in observation keeps the local row decisions, job readback digests and map heads in memory. A second submitter can request the same work without taking credit for it. Existing job files, maps and CLI reports remain unchanged.

- [batch.py](../../../../jobs/batch.py)
- [batch_observation.py](../../../../jobs/batch_observation.py)
- [test_batch_observation.py](../../../../jobs/test_batch_observation.py)

```json
{
  "evidence": {
    "jobs/batch.py": "c8f723978f5ddba419386549872c1a965e2e953495b7fe78e2fc6aa6181585e5",
    "jobs/batch_observation.py": "2988c3280b7f16fbc1805f1d76c19a523966613c05407ec70e32d74502054e29",
    "jobs/test_batch_observation.py": "3677709b7daa1147b32e9e84a55c96d62513f36f5f06d9ecdccf964bcea42d3f"
  },
  "id": "batch-observation",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "An opt-in observation keeps the local row decisions, job readback digests and map heads in memory. A second submitter can request the same work without taking credit for it. Existing job files, maps and CLI reports remain unchanged.",
  "title": "Distinguish a batch request from the files it wrote"
}
```
