# Run a release check behind a readiness

A job's steps have an empty home and saw neither the JDK nor the kept JARs, so the check would have failed as a real job. Its readiness now fetches the published JARs through the resolver's door and declares what the machine holds. A download that failed can't pass as a JAR that was never published: the last file is asked for only when every request was answered. A resolution is given the results its requester was given.

- [pipeline.py](../../../../jobs/pipeline.py)
- [test_job_attempt_events.py](../../../../jobs/test_job_attempt_events.py)
- [release_check.py](../../../../llm-dlc/tools/release_check.py)
- [test_release_check.py](../../../../llm-dlc/tools/test_release_check.py)
- [Previous change](../../2026/12/proof-release-controls-de67c2db0eda586a.md)

```json
{
  "evidence": {
    "jobs/pipeline.py": "e3110dfcc1d15d8f35c10faedf1e2e04218e778218b71aaeaa0f847340119f56",
    "jobs/test_job_attempt_events.py": "a0033006cf873436db3ec2e09d5cd54e5c1b11a4663f4ab490527b508458eab8",
    "llm-dlc/tools/release_check.py": "ee3c3826be33d7fc53e29ee8fb18fe864787d4ba1e51ea2ab4a9dcc31563aaf6",
    "llm-dlc/tools/test_release_check.py": "8a15962ca5aaedb615ba329c21700dd566e92bfc72f3ccc9d6c5715d975e4bb7"
  },
  "id": "proof-release-controls",
  "kind": "correction",
  "previous": "itl/changes/2026/12/proof-release-controls-de67c2db0eda586a.md",
  "schema": "itl-change/v1",
  "scope": "A job's steps have an empty home and saw neither the JDK nor the kept JARs, so the check would have failed as a real job. Its readiness now fetches the published JARs through the resolver's door and declares what the machine holds. A download that failed can't pass as a JAR that was never published: the last file is asked for only when every request was answered. A resolution is given the results its requester was given.",
  "title": "Run a release check behind a readiness"
}
```
