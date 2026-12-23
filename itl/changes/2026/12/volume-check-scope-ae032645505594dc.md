# Keep storage checks fresh for writes inside a job view

A read-only job view reused one volume check even for a router with a different mount requirement or a write nested in the view. The cache now includes the required mount and filesystem UUID. Writers check again before creating input locks and under the journal lock. In a disposable fixture, a missing mount refused both writes while repeated queries retained their original answer.

- [storage.py](../../../../jobs/storage.py)
- [test_storage.py](../../../../jobs/test_storage.py)

```json
{
  "evidence": {
    "jobs/storage.py": "b24cb7612d982d1fd6d25fa076e96930b42427cb2a8bc5ac1433bcca091a3ea9",
    "jobs/test_storage.py": "9f850658e602eaca1971a1fc161a57ee90c9f49370e9e381fa0baeb723bc2e12"
  },
  "id": "volume-check-scope",
  "kind": "regression",
  "schema": "itl-change/v1",
  "scope": "A read-only job view reused one volume check even for a router with a different mount requirement or a write nested in the view. The cache now includes the required mount and filesystem UUID. Writers check again before creating input locks and under the journal lock. In a disposable fixture, a missing mount refused both writes while repeated queries retained their original answer.",
  "title": "Keep storage checks fresh for writes inside a job view"
}
```
