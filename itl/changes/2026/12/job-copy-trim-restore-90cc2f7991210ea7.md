# Protect unpublished proof sources before trimming

Protected mode binds each distinct source to a local pin and an incremental private bundle. Trimming waits for verified custody. A cold restore drill checks that two jobs can recover from the published base and one bundle.

- [pipeline.py](../../../../jobs/pipeline.py)
- [repository_cleanup.py](../../../../jobs/repository_cleanup.py)
- [repository_source.py](../../../../jobs/repository_source.py)
- [storage.md](../../../../jobs/storage.md)
- [test_repository_cleanup.py](../../../../jobs/test_repository_cleanup.py)
- [Previous change](../../2026/12/job-copy-trim-restore-6d49319d898ad045.md)

```json
{
  "evidence": {
    "jobs/pipeline.py": "a30940e444347b59afd632b3e804d5e2ad5d8879289f93de470acee3cd25c599",
    "jobs/repository_cleanup.py": "7ed9451b260a86cc1a26ecc3a03a9918068b48336946c1f10d2b63d768a9bd13",
    "jobs/repository_source.py": "bd9c5e8d0dcbd0f88f7c90ead77643018b6b6f6edbd8672c7f700d01fd1f5e87",
    "jobs/storage.md": "43a39ec1f23468dc33c08ce816b59ce259e8988dbd13fcadab9a65b05804a4b9",
    "jobs/test_repository_cleanup.py": "3ef4b6edabb09adf99c6d870a1c510df1065cefe0661aa4677e4163cb155548f"
  },
  "id": "job-copy-trim-restore",
  "kind": "capability",
  "previous": "itl/changes/2026/12/job-copy-trim-restore-6d49319d898ad045.md",
  "schema": "itl-change/v1",
  "scope": "Protected mode binds each distinct source to a local pin and an incremental private bundle. Trimming waits for verified custody. A cold restore drill checks that two jobs can recover from the published base and one bundle.",
  "title": "Protect unpublished proof sources before trimming"
}
```
