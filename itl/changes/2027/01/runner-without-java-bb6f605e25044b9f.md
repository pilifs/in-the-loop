# Job runner works without the Java project

The runner submits, runs, collects and reports a generic job in a checkout without the Java project or a JDK, and a proof waits there. Eight setup modules and the verification adapter are in projects/java-proof-workflow/workloads. The old commands and the keys of prepared tasks stay.

- [run_evidence.py](../../../../build/checks/run_evidence.py)
- [layout.py](../../../../build/libs/layout.py)
- [rehearse_workloads.py](../../../../factory/services/rehearse_workloads.py)
- [test_runner_alone.py](../../../../jobs/test_runner_alone.py)

```json
{
  "evidence": {
    "build/checks/run_evidence.py": "fb065e22ca751cb12e5111c0931590c2d9a3b4b904cff07e949e717143776132",
    "build/libs/layout.py": "91baa04bb5d97c03fb16f3d45d1fb952ab3aa9b1c17e1c072e917f391edb7eaf",
    "factory/services/rehearse_workloads.py": "0d36789b820a766f8cc29bd1899a8d14211f40f13b16f2775ae7b09ef1fa34f7",
    "jobs/test_runner_alone.py": "e8cb889e68a998a4b1273c32595c265077f081a6b5ce0458e7c8314cfb40c339"
  },
  "id": "runner-without-java",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "The runner submits, runs, collects and reports a generic job in a checkout without the Java project or a JDK, and a proof waits there. Eight setup modules and the verification adapter are in projects/java-proof-workflow/workloads. The old commands and the keys of prepared tasks stay.",
  "title": "Job runner works without the Java project"
}
```
