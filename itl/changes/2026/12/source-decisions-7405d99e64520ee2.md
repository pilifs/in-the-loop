# Keep public history for machine-local source decisions

A person can review and record source grants and replacements without letting a repository edit grant permission. Pending decisions survive an interrupted commit.

- [README.md](../../../../jobs/README.md)
- [pipeline.py](../../../../jobs/pipeline.py)
- [source_grants.py](../../../../jobs/source_grants.py)
- [test_source_grants.py](../../../../jobs/test_source_grants.py)

```json
{
  "evidence": {
    "jobs/README.md": "aa34a73dbd32f88799cc7dd07bd3c61503036375eec8ec4bd188800e4b4a3810",
    "jobs/pipeline.py": "4c1b46232f85dbd10b0ebb0496ab928d7219e60bb88f755719e8ba9cb4f60f82",
    "jobs/source_grants.py": "d34bb475ea9b56c4440c5a580cee521fb4c99bb81ee2e596acd36dafbe5b32dc",
    "jobs/test_source_grants.py": "20adb843c233b22b59466d4ca3c2a39c142fd877dd57e66be1512e9076b2073d"
  },
  "id": "source-decisions",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "A person can review and record source grants and replacements without letting a repository edit grant permission. Pending decisions survive an interrupted commit.",
  "title": "Keep public history for machine-local source decisions"
}
```
