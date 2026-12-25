# Count all files fetched after the first run and honor expected exits

The trial fetched 27 files for U16 and 17 for U18 after the first run, including the files fetched during retries. The estimated time loss is unchanged. Retrying a step now uses the same expected exit codes as the offline check.

- [readiness.py](../../../../jobs/readiness.py)
- [test_readiness.py](../../../../jobs/test_readiness.py)
- [trial-results.md](../../../../verification/setups/setup-three-builds-trial/trial-results.md)
- [Previous change](../../2026/12/setup-shorter-first-run-0be8b8e53db90392.md)

```json
{
  "evidence": {
    "jobs/readiness.py": "e2ad4668a896e3b991a3dc2dfc62be1728b91890cc88f662aec22bd7c56cbf6e",
    "jobs/test_readiness.py": "b539c5c5839bd9327e74b3656ae22a4345682c8f4f7546df3e56b0c742976c6e",
    "verification/setups/setup-three-builds-trial/trial-results.md": "cc64308b235cba202d0301edc915f2a77c0db2047d70fe86926ad8a73d6d0be6"
  },
  "id": "setup-shorter-first-run",
  "kind": "correction",
  "previous": "itl/changes/2026/12/setup-shorter-first-run-0be8b8e53db90392.md",
  "schema": "itl-change/v1",
  "scope": "The trial fetched 27 files for U16 and 17 for U18 after the first run, including the files fetched during retries. The estimated time loss is unchanged. Retrying a step now uses the same expected exit codes as the offline check.",
  "title": "Count all files fetched after the first run and honor expected exits"
}
```
