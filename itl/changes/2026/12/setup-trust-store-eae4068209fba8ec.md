# Use the runner's own keytool to prepare test trust stores

The runner prepares a copy before entering the task sandbox. A task can declare a JDK as an input without choosing which program the runner executes on the host.

- [readiness.py](../../../../jobs/readiness.py)
- [test_door.py](../../../../jobs/test_door.py)

```json
{
  "evidence": {
    "jobs/readiness.py": "10c7703dd5949c28b2168832e4428c6c8850a2478bf888f5486e34cd468d17bf",
    "jobs/test_door.py": "75e84e93d9a151f76bf1d8ca4a7eefec4a219efe610e247d223631625db23c75"
  },
  "id": "setup-trust-store",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "The runner prepares a copy before entering the task sandbox. A task can declare a JDK as an input without choosing which program the runner executes on the host.",
  "title": "Use the runner's own keytool to prepare test trust stores"
}
```
