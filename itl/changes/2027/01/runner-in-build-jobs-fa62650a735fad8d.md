# Job runner code is in build/jobs

58 modules and three job types are in build/jobs. Every old command and import in jobs/ stays. A running runner hands over to the new place by itself when no job runs, and back again. Modules whose content is in recorded keys, the door of a sandboxed task, schemas, the storage policy and tests stay in jobs/.

- [test_moved_checks.py](../../../../build/checks/test_moved_checks.py)
- [pipeline.py](../../../../build/jobs/pipeline.py)
- [rehearse_runner.py](../../../../factory/services/rehearse_runner.py)
- [restructure.md](../../../../restructure.md)

```json
{
  "evidence": {
    "build/checks/test_moved_checks.py": "b8135b5a2351588e3bd6566aaf6d5da667d09a6b1b17652bcd8b665b2b69eacd",
    "build/jobs/pipeline.py": "d710879db119a56ef5c3b1fc6d5aa7506b1ca9b5fbaa5c556c5fca5688fc4cfb",
    "factory/services/rehearse_runner.py": "b1933e25e57672cac5b7585e5a530379d6a6806815f50d520ec261974bd5c85c",
    "restructure.md": "b1c87089a627bd5b2d9b956525aaf827bb5de84999be67f35b6f3453c1df7288"
  },
  "id": "runner-in-build-jobs",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "58 modules and three job types are in build/jobs. Every old command and import in jobs/ stays. A running runner hands over to the new place by itself when no job runs, and back again. Modules whose content is in recorded keys, the door of a sandboxed task, schemas, the storage policy and tests stay in jobs/.",
  "title": "Job runner code is in build/jobs"
}
```
