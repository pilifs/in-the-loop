# Recognize an unissued first attempt after preflight interruption

Before the first store moves, its provisional intent is the same file as the host reservation. Under the session lock an exact link and matching ownership marker can prove no delivery was possible. Reconciliation and the next matching launch can release it. A missing store or a copy of the record is insufficient.

- [managed_worker.py](../../../../factory/clients/managed_worker.py)
- [test_managed_worker.py](../../../../llm-dlc/tools/test_managed_worker.py)

```json
{
  "evidence": {
    "factory/clients/managed_worker.py": "05a4ef0b7de72781d3f1bb30bf8668f5725188d25e1176549b5e9757d2fce24a",
    "llm-dlc/tools/test_managed_worker.py": "43bb806bd5ead0c4becf5e99fe4b843c8499e20d71a8474520f2d9252fe3ce8d"
  },
  "id": "offline-unissued-intent",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "Before the first store moves, its provisional intent is the same file as the host reservation. Under the session lock an exact link and matching ownership marker can prove no delivery was possible. Reconciliation and the next matching launch can release it. A missing store or a copy of the record is insufficient.",
  "title": "Recognize an unissued first attempt after preflight interruption"
}
```
