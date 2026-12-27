# Count initial jobs and require one announcement commit

Compare a root commit with the empty tree. Resolve an explicit revision to one commit before reading the parent header so a range cannot contribute partial job IDs. Align the result field description with the direct commit and independent keeper routes.

- [README.md](../../../../jobs/README.md)
- [pipeline.py](../../../../jobs/pipeline.py)
- [result.schema.json](../../../../jobs/schema/result.schema.json)
- [test_job_announcements.py](../../../../jobs/test_job_announcements.py)
- [job-announcement-results.md](../../../../llm-dlc/loops/job-announcement-results.md)
- [Previous change](../../2026/12/job-announcements-5f2785f4b98f7b6a.md)

```json
{
  "evidence": {
    "jobs/README.md": "3403b39d7dd4629795ef321a9aba9e5d01dc80475685760486d2747f12854ad9",
    "jobs/pipeline.py": "a8870a1d608022c7f280ccc7e5dd469ead57b618fd9ff8eb1941f54f800d54ac",
    "jobs/schema/result.schema.json": "adde429598444db164bfd65efd0b130702ac2643cbd7c05a9c36b1da574e0b52",
    "jobs/test_job_announcements.py": "ba4572469468910522b5ef2d0424f53ca9f34980c176471241b939c4e78dfa80",
    "llm-dlc/loops/job-announcement-results.md": "e0c59418be438fcd48597944035ee367b24c66c4ac325eed2c17a4b047fecd31"
  },
  "id": "job-announcements",
  "kind": "correction",
  "previous": "itl/changes/2026/12/job-announcements-5f2785f4b98f7b6a.md",
  "schema": "itl-change/v1",
  "scope": "Compare a root commit with the empty tree. Resolve an explicit revision to one commit before reading the parent header so a range cannot contribute partial job IDs. Align the result field description with the direct commit and independent keeper routes.",
  "title": "Count initial jobs and require one announcement commit"
}
```
