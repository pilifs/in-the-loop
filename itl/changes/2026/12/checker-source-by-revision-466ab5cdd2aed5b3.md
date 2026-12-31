# Find the checker's source at each job's own commit

The job runner, its cache and the evidence review ask one rule where a commit keeps the source of jvmcontract, today's folder or the planned one. A real Cargo.toml that names the crate counts, and two of them are refused. All past receipts keep their answer, and nothing has moved.

- [verification.py](../../../../jobs/workloads/verification.py)
- [checker_source.py](../../../../llm-dlc/tools/checker_source.py)
- [project_first_evidence.py](../../../../llm-dlc/tools/project_first_evidence.py)
- [test_checker_source.py](../../../../llm-dlc/tools/test_checker_source.py)
- [restructure.md](../../../../restructure.md)
- [Previous change](../../2026/12/checker-source-by-revision-3dcf4b170a541b8f.md)

```json
{
  "evidence": {
    "jobs/workloads/verification.py": "7f3820b71bd186f0ea8d04521ff4d16ccd3e2382931da4c1da1c3c360c858f71",
    "llm-dlc/tools/checker_source.py": "4cd775e76b10dfb21a72ac3a194e8d3a2cf7b2b0c0e33149dbc803854629ad2c",
    "llm-dlc/tools/project_first_evidence.py": "10132fb29b1e9e89b107060acd877469ce57aa694a1548bc784522ae59e6829d",
    "llm-dlc/tools/test_checker_source.py": "92d153ea5604bc1d8e63a674c49e8268476a35c69a03e8af58ab027f2d61e2de",
    "restructure.md": "f3b8657ef53e4f453871260714a53da348558cf809c0b4f2f3b0ecdbd06e04d4"
  },
  "id": "checker-source-by-revision",
  "kind": "capability",
  "previous": "itl/changes/2026/12/checker-source-by-revision-3dcf4b170a541b8f.md",
  "schema": "itl-change/v1",
  "scope": "The job runner, its cache and the evidence review ask one rule where a commit keeps the source of jvmcontract, today's folder or the planned one. A real Cargo.toml that names the crate counts, and two of them are refused. All past receipts keep their answer, and nothing has moved.",
  "title": "Find the checker's source at each job's own commit"
}
```
