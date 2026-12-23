# Resume setup against the requested pins and only repair selected cases

A legacy task can retain an earlier revision, a queue outage can look like a need for a new pin and one case can repeat another's repair. Compare the saved revisions, stop on an unreadable queue and limit automatic repairs and commits to their requested inputs.

- [setup.py](../../../../jobs/setup.py)
- [setup_prepare.py](../../../../jobs/setup_prepare.py)
- [test_setup.py](../../../../jobs/test_setup.py)
- [test_template.py](../../../../jobs/test_template.py)

```json
{
  "evidence": {
    "jobs/setup.py": "f2f3e8c297bc0ae9f1d421e0151f021a5bfe60ade43ff3e13c7a5e53fb800de4",
    "jobs/setup_prepare.py": "9ff22e702351dd968da1b540907a073f84fae5b59f4d1f7da9ba80ccb096f4e6",
    "jobs/test_setup.py": "7eb6def421e051f6d65ec8faf101ed34dfe20b94d70ac77098c627272c137d1c",
    "jobs/test_template.py": "bc06e99d21433058e787368a6c36933eb74724d341d1f0e8880188709a45cadb"
  },
  "id": "setup-prepare-resume",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "A legacy task can retain an earlier revision, a queue outage can look like a need for a new pin and one case can repeat another's repair. Compare the saved revisions, stop on an unreadable queue and limit automatic repairs and commits to their requested inputs.",
  "title": "Resume setup against the requested pins and only repair selected cases"
}
```
