# Serialize stop and resume across workspaces

A shared lock orders changes to the job admission mark. A resume that detects a replaced mark leaves it intact and does not nudge the runner. Keep the existing JSON escaping for filesystem bytes.

- [README.md](../../../../jobs/README.md)
- [pipeline.py](../../../../jobs/pipeline.py)
- [test_disk_admission.py](../../../../jobs/test_disk_admission.py)

```json
{
  "evidence": {
    "jobs/README.md": "060aed7e5939a712cf60a875b58c8bb6ca3b40096201cb0db372c10f056af7d9",
    "jobs/pipeline.py": "a9c0548f55a951fc8d58086e1848349feae66c1d63c737850b0fb265eaf9ab62",
    "jobs/test_disk_admission.py": "1046652509e9ffcb67255d472fca7d6ec05c49abaad3e2b0b86e47064ec5bb8e"
  },
  "id": "admission-stop-mark",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "A shared lock orders changes to the job admission mark. A resume that detects a replaced mark leaves it intact and does not nudge the runner. Keep the existing JSON escaping for filesystem bytes.",
  "title": "Serialize stop and resume across workspaces"
}
```
