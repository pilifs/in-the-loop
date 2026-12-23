# Retry a missing runner record without repeating the work

The runner remembers a decision only after it saves successfully. An incomplete worker snapshot leaves a gap. Later held jobs skip an unnecessary format read once handover is wanted. Unavailable shared paths can use private state. Source list observations remain optional and never replace permission checks.

- [admission_look.py](../../../../jobs/admission_look.py)
- [pipeline.py](../../../../jobs/pipeline.py)
- [readiness.py](../../../../jobs/readiness.py)
- [storage_cli.py](../../../../jobs/storage_cli.py)
- [test_readiness.py](../../../../jobs/test_readiness.py)
- [test_workloads.py](../../../../jobs/test_workloads.py)
- [resolution.py](../../../../jobs/workloads/resolution.py)
- [costs.json](../../../../lib/tests/costs.json)
- [test_pipeline.py](../../../../verification/test_pipeline.py)

```json
{
  "evidence": {
    "jobs/admission_look.py": "7e3f36c8e05a3bf365aa7fec2cc89584812e54bae12c1c19c586f18897314f78",
    "jobs/pipeline.py": "51d3b4c58e9aadb8a3a664c3ae4efb4dab7276705f0e2290bf3962dc25471083",
    "jobs/readiness.py": "f3d4fc30c495d90a39f4a7904a1eba192219ec80789d520f358bf88c977f56e8",
    "jobs/storage_cli.py": "743edbfda64fcab28df12f9dbd2666c89c80d0f9e4e6d08a349f6fdf3d799569",
    "jobs/test_readiness.py": "ee8f789ab976a5b21f89e591165effd74e56a91322760307a4402c06451d448a",
    "jobs/test_workloads.py": "ad17245ea78679bb2aa687baac124ea408e3c47f5a90e0b56abc4a63edafd57e",
    "jobs/workloads/resolution.py": "2a2623c42bd3b82f774223003c454535668c7f23ac8dc10b52497002a84cb04b",
    "lib/tests/costs.json": "eb1142817f8163a804588bfca4b37c2c798fa3f1a33528c38585dd98d51eab43",
    "verification/test_pipeline.py": "be6d0ed32b63fda3788c4f4e429bcb5ea662ae2fe0573dc38e30bc1f53e4d2e4"
  },
  "id": "retry-unsaved-admission",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "The runner remembers a decision only after it saves successfully. An incomplete worker snapshot leaves a gap. Later held jobs skip an unnecessary format read once handover is wanted. Unavailable shared paths can use private state. Source list observations remain optional and never replace permission checks.",
  "title": "Retry a missing runner record without repeating the work"
}
```
