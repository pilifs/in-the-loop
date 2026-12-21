# Check setup template digests before writing readiness operations

Setup checks effective spec pins for case and rebuild tasks before publishing any task. An invalid spec no longer has to reach the resolver to surface a mismatch.

- [setup.py](../../../../jobs/setup.py)
- [test_setup_hardening.py](../../../../jobs/test_setup_hardening.py)

```json
{
  "evidence": {
    "jobs/setup.py": "50e931fd39e7b6711f0ac9824bc9be71d67efa650b505dd08f6ac14c61af3858",
    "jobs/test_setup_hardening.py": "8612408708f6535b0dff8c91ed09a44f92e1f51ac7e18d3075c72197a3b97173"
  },
  "id": "factory-template-spec",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "Setup checks effective spec pins for case and rebuild tasks before publishing any task. An invalid spec no longer has to reach the resolver to surface a mismatch.",
  "title": "Check setup template digests before writing readiness operations"
}
```
