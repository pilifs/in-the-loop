# Keep each readiness resolver with its chosen requester’s inputs

Two requests can share a readiness and a source revision, while only one has collector inputs. The resolver now takes the selected requester’s inputs even when it has none. This prevents a second requester from supplying unrelated results or a staged review.

- [README.md](../../../../jobs/README.md)
- [pipeline.py](../../../../jobs/pipeline.py)
- [test_job_attempt_events.py](../../../../jobs/test_job_attempt_events.py)
- [Previous change](../../2026/12/proof-release-controls-957d5f4be599f455.md)

```json
{
  "evidence": {
    "jobs/README.md": "af29a80eca3fdfe0bf55b5674ca1d4e08b22865505f2417a7c76bfc99590df64",
    "jobs/pipeline.py": "6af2b88663f8881abe9db0741276e60d8798125ab138d44e117ae07e2687bbfd",
    "jobs/test_job_attempt_events.py": "fb54545fc4b7d180866870f7bc87a8edec484f8fb7b00f2c21693f37d673411a"
  },
  "id": "proof-release-controls",
  "kind": "correction",
  "previous": "itl/changes/2026/12/proof-release-controls-957d5f4be599f455.md",
  "schema": "itl-change/v1",
  "scope": "Two requests can share a readiness and a source revision, while only one has collector inputs. The resolver now takes the selected requester’s inputs even when it has none. This prevents a second requester from supplying unrelated results or a staged review.",
  "title": "Keep each readiness resolver with its chosen requester’s inputs"
}
```
