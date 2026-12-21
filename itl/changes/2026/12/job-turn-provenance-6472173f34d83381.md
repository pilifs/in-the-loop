# Retain the submitting work cycle across job collection

Single jobs record the current submission and can carry a scoped leg and cycle. A retry clears inherited attribution. The private time review and snapshot inventory consume the same turn metadata and reject differently typed spec copies. Public viewer rows and deterministic batch submission remain compatible.

- [family_gate.py](../../../../jobs/family_gate.py)
- [pipeline.py](../../../../jobs/pipeline.py)
- [job-format.json](../../../../jobs/schema/job-format.json)
- [test_formats.py](../../../../jobs/test_formats.py)
- [feature-loop.sh](../../../../llm-dlc/tools/feature-loop.sh)
- [capture.py](../../../../llm-dlc/tools/loop_review/capture.py)
- [test_viewer_snapshot_jobs.py](../../../../llm-dlc/tools/test_viewer_snapshot_jobs.py)
- [job_history.py](../../../../llm-dlc/tools/viewer_snapshot/job_history.py)

```json
{
  "brief": "getintheloop-north-star-2",
  "evidence": {
    "jobs/family_gate.py": "a6450e0acc178a795f242d3a02fb226e0969d18eb83c427cbf4a777ac2439664",
    "jobs/pipeline.py": "1fe28bdf35123434865c0b746c47b612a995c9505b1db5aff553f76f26cbf2b2",
    "jobs/schema/job-format.json": "3428f8f6f327d26a55b111c7f7fd977ceb5340a008f384f90c85148bb997398a",
    "jobs/test_formats.py": "a063667d99e14c92edadafd1548cbf571febcdac105a2bcf536deee238c3e024",
    "llm-dlc/tools/feature-loop.sh": "9fe988b482eaff1bbae7dbad7a19de6189eb8825447a07b21a043e9de993c462",
    "llm-dlc/tools/loop_review/capture.py": "33810819a1dc160d79eca9c79a658f6200bc7a9daf7c6284872f28a68e82bf65",
    "llm-dlc/tools/test_viewer_snapshot_jobs.py": "338e010acaf7c2a4022843f029d9b3bbd11e34ff5550df034d97dbd1e14c8207",
    "llm-dlc/tools/viewer_snapshot/job_history.py": "c825e85b68760097da45897ff917fe27a22a046d78fb5f1b5885a1216b17aafc"
  },
  "id": "job-turn-provenance",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "Single jobs record the current submission and can carry a scoped leg and cycle. A retry clears inherited attribution. The private time review and snapshot inventory consume the same turn metadata and reject differently typed spec copies. Public viewer rows and deterministic batch submission remain compatible.",
  "title": "Retain the submitting work cycle across job collection"
}
```
