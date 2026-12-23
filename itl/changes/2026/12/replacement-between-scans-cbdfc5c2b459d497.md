# Skip a queued job when its replacement passes between scans

In a one-worker fixture the replacement passed first, then the runner started the original from its earlier queue. The runner now records worker results under the admission lock and checks for a passing replacement before prerequisites and at start. An explicit run by ID still works. The view identifies the job that passed and an exact-ID collection wait reports a hold immediately.

- [job_attention.py](../../../../jobs/job_attention.py)
- [pipeline.py](../../../../jobs/pipeline.py)
- [scheduling.py](../../../../jobs/scheduling.py)
- [test_view.py](../../../../jobs/test_view.py)

```json
{
  "evidence": {
    "jobs/job_attention.py": "86c6fd66c5b6bf557559d8085533917d4f68ee3833e662b15c9bf48c782b3611",
    "jobs/pipeline.py": "f7870c26b2575ed3d1197ab8ef4b04bf4ace6a0b111de7073dc7b4dce52f0e64",
    "jobs/scheduling.py": "138cd2e5c96ba6a2df083e3b12e2860cd77aa13a4d1ee4ca3649d5c5e3e2a1d3",
    "jobs/test_view.py": "6020f69b523348603c5118c6b4dba373fe9b9c9681df77498bf9a671c84da0ff"
  },
  "id": "replacement-between-scans",
  "kind": "regression",
  "schema": "itl-change/v1",
  "scope": "In a one-worker fixture the replacement passed first, then the runner started the original from its earlier queue. The runner now records worker results under the admission lock and checks for a passing replacement before prerequisites and at start. An explicit run by ID still works. The view identifies the job that passed and an exact-ID collection wait reports a hold immediately.",
  "title": "Skip a queued job when its replacement passes between scans"
}
```
