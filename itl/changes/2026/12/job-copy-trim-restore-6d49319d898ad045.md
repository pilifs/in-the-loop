# Trim collected repository exports behind storage leases

A low-priority worker checks admitted results and verified originals before reclaiming Git files. Live exports and their review lists stay exclusive during cleanup and recovery. Operator control starts off.

- [job_copies_until_itl.py](../../../../jobs/job_copies_until_itl.py)
- [pipeline.py](../../../../jobs/pipeline.py)
- [repository_cleanup.py](../../../../jobs/repository_cleanup.py)
- [storage.md](../../../../jobs/storage.md)
- [storage.py](../../../../jobs/storage.py)
- [test_job_copies_until_itl.py](../../../../jobs/test_job_copies_until_itl.py)
- [test_repository_cleanup.py](../../../../jobs/test_repository_cleanup.py)
- [Previous change](../../2026/12/job-copy-trim-restore-31677918eab48522.md)

```json
{
  "evidence": {
    "jobs/job_copies_until_itl.py": "7ea55d102674ba5b4f21ebb4a606946256663777ca3de52a9660bc9d3b0aab64",
    "jobs/pipeline.py": "10ddddcfbeef75de54d03b1de9ba03a23275effc4a112e1ec43b2d1bd55d67be",
    "jobs/repository_cleanup.py": "558ea365c569ea88617f4682d3c19e9cad4de10437cbe0286083931f437d4213",
    "jobs/storage.md": "6b0b595005d4e447e9550a4f3cc235e014abc7a277e9ba214cde236626d85383",
    "jobs/storage.py": "82903b5f5c676afef0049e786712c68469aab7080a5959db381321f7636a191e",
    "jobs/test_job_copies_until_itl.py": "27ca6844aee4fb23a735e78eaa8b2ce2afbcef628d4e392c08e9db9457e48051",
    "jobs/test_repository_cleanup.py": "f6edbc24e16d88554e90887522ba80fc8aa231288bfd998f17d243ae8f3d80e5"
  },
  "id": "job-copy-trim-restore",
  "kind": "capability",
  "previous": "itl/changes/2026/12/job-copy-trim-restore-31677918eab48522.md",
  "schema": "itl-change/v1",
  "scope": "A low-priority worker checks admitted results and verified originals before reclaiming Git files. Live exports and their review lists stay exclusive during cleanup and recovery. Operator control starts off.",
  "title": "Trim collected repository exports behind storage leases"
}
```
