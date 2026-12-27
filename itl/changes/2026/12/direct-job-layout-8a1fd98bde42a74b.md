# Reserve a direct job ID across both layouts

A single submit checks the flat and dated paths together under its checkout's publication lock before writing readiness requests. Equivalent retries reuse the existing job. Conflicting generated IDs and ambiguous or unreadable destinations stop. Forced replacements of explicit IDs keep the original location.

- [README.md](../../../../jobs/README.md)
- [pipeline.py](../../../../jobs/pipeline.py)
- [test_submission_identity.py](../../../../jobs/test_submission_identity.py)

```json
{
  "evidence": {
    "jobs/README.md": "aa0991f218f364f98f614fe59d24020ada74a55946d1677ad7766d36d78f487a",
    "jobs/pipeline.py": "78452245d0cbb37bcf6ba343489983747e39dddc50b1f633fce5afe01183d439",
    "jobs/test_submission_identity.py": "65bf8da8bef5f223c10ced0c0ae98e5636882e7ae1e13144bb776ed83f2cdbd7"
  },
  "id": "direct-job-layout",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "A single submit checks the flat and dated paths together under its checkout's publication lock before writing readiness requests. Equivalent retries reuse the existing job. Conflicting generated IDs and ambiguous or unreadable destinations stop. Forced replacements of explicit IDs keep the original location.",
  "title": "Reserve a direct job ID across both layouts"
}
```
