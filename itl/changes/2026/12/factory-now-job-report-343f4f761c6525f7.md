# Reuse job listings across heads in factory now

One report lists each distinct job tree once, resolves repeated immutable revisions once and uses per-file history for small additions. Every head retains its own source checks and diagnostics. Scheduling and the dark comparisons keep their existing reads.

- [README.md](../../../../factory/README.md)
- [jobs.py](../../../../factory/commands/jobs.py)
- [now.py](../../../../factory/commands/now.py)
- [test_commands.py](../../../../factory/test_commands.py)
- [job_report.py](../../../../jobs/job_report.py)
- [pipeline.py](../../../../jobs/pipeline.py)
- [test_job_report.py](../../../../jobs/test_job_report.py)

```json
{
  "evidence": {
    "factory/README.md": "6be8e01411430378e22f12752e24a8e073434e512c19b095493945a33ae30dde",
    "factory/commands/jobs.py": "d3ea26c346947fc8b0a754ce11905f377f88d8142e9fbb3bc2fbce314cd6a697",
    "factory/commands/now.py": "7c8d9327d669538c43c563a103b768a229decbca93d7cb0b58ed0cf3f9dfa827",
    "factory/test_commands.py": "e8e5abd5f028ca198dcc509e4e7e61663c75cd4102c5342ab6c4d13969be7399",
    "jobs/job_report.py": "f7e4c073aeee6d53610f1397ba14532004d9958c2efd89dc9db779c8e03090fb",
    "jobs/pipeline.py": "390227bc3ad3a1683cd4af277bbf33972ac6c9ae42a02089abafdaabc8ebacc9",
    "jobs/test_job_report.py": "add6284af1797c92116c4889076fa54d02d432abebd22aee3da2c77417b428fd"
  },
  "id": "factory-now-job-report",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "One report lists each distinct job tree once, resolves repeated immutable revisions once and uses per-file history for small additions. Every head retains its own source checks and diagnostics. Scheduling and the dark comparisons keep their existing reads.",
  "title": "Reuse job listings across heads in factory now"
}
```
