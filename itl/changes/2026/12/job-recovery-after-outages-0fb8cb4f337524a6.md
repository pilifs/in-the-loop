# Check claim ownership and retain unreadable staging workspaces

A reused process number no longer keeps a stale local job running. Uncertain ownership keeps the claim visible. A handover preserves inaccessible result locations and holds possible duplicates until access returns or a person retires that pointer.

- [README.md](../../../../jobs/README.md)
- [claim_owner.py](../../../../jobs/claim_owner.py)
- [pipeline.py](../../../../jobs/pipeline.py)
- [staged_workspaces.py](../../../../jobs/staged_workspaces.py)
- [job-recovery-set-5-results.md](../../../../llm-dlc/loops/job-recovery-set-5-results.md)

```json
{
  "evidence": {
    "jobs/README.md": "6edd082ed72c0351a26f7e225ab93d6fd115649df7b9db393362a1f63e1a0459",
    "jobs/claim_owner.py": "3ba04800e16aa4b4e500310713ba857bfb1ee9787bc46d2179c10d419dfe920d",
    "jobs/pipeline.py": "ad3b368087a5b144d340518e6d298e715d58c259f08c96a2d0bd7f2c01471c89",
    "jobs/staged_workspaces.py": "5c3d818558b22648a4decb2cff223520a2925470068ee090c90e54bd67aa64d6",
    "llm-dlc/loops/job-recovery-set-5-results.md": "d039bdb7f48d3567527c984eaad29da8ae2afe2efef4b5a0c0ab39aed71b8d8a"
  },
  "id": "job-recovery-after-outages",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "A reused process number no longer keeps a stale local job running. Uncertain ownership keeps the claim visible. A handover preserves inaccessible result locations and holds possible duplicates until access returns or a person retires that pointer.",
  "title": "Check claim ownership and retain unreadable staging workspaces"
}
```
