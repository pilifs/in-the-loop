# Announce the jobs a merge brings to the line

A direct commit now passes the Git revision it examined to the pipeline. A merge counts each job ID new to the first parent once across both layouts. A configured writer can still return without a direct announcement, and the keeper can nudge independently.

- [sync.py](../../../../factory/older/sync.py)
- [commit.py](../../../../factory/older/sync_commands/commit.py)
- [README.md](../../../../jobs/README.md)
- [pipeline.py](../../../../jobs/pipeline.py)
- [test_job_announcements.py](../../../../jobs/test_job_announcements.py)
- [job-announcement-results.md](../../../../llm-dlc/loops/job-announcement-results.md)
- [README.md](../../../../verification/README.md)
- [workflow-v1.json](../../../../verification/replay/workflow-v1.json)

```json
{
  "evidence": {
    "factory/older/sync.py": "4990245507045481489b3b7e776eca948336babe8bf62934adfe567c20f6bc76",
    "factory/older/sync_commands/commit.py": "fb26ba7f57f6d131c7b81dfd746f5d1706a6a7670c33713def040f886f6bae95",
    "jobs/README.md": "d378a2ee6ba027dcf702a7ca44147c516d0354d9dbcf370ad2da097abba52766",
    "jobs/pipeline.py": "80e010ac3e5fec850db1e46a0c021caa935baf12826434e465b779cc80f76f63",
    "jobs/test_job_announcements.py": "f4a982c5b85f2f8473ee685525324b5b011f4c6d0cc03575d0e92e53ba6483fc",
    "llm-dlc/loops/job-announcement-results.md": "97259227b150601303f6173a223747be46d7b3a530c6153324e7514df5475129",
    "verification/README.md": "dc2ca4941d595c812a8d9a51d31e98a07523812a0bff5127b03cd29764c9c413",
    "verification/replay/workflow-v1.json": "a43bf4a622dbcc542f1f4cad9fe4405d71eb36679593575239deafdad7adc722"
  },
  "id": "job-announcements",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "A direct commit now passes the Git revision it examined to the pipeline. A merge counts each job ID new to the first parent once across both layouts. A configured writer can still return without a direct announcement, and the keeper can nudge independently.",
  "title": "Announce the jobs a merge brings to the line"
}
```
