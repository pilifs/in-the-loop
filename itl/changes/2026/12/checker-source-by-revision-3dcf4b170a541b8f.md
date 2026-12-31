# Find the checker's source at each job's own commit

The job runner, its cache and the evidence review ask one rule where a commit keeps the source of jvmcontract, today's folder or the planned one. Two checkers in one commit are refused. All past receipts keep their answer, and nothing has moved.

- [verification.py](../../../../jobs/workloads/verification.py)
- [checker_source.py](../../../../llm-dlc/tools/checker_source.py)
- [project_first_evidence.py](../../../../llm-dlc/tools/project_first_evidence.py)
- [test_checker_source.py](../../../../llm-dlc/tools/test_checker_source.py)
- [restructure.md](../../../../restructure.md)

```json
{
  "evidence": {
    "jobs/workloads/verification.py": "1767cb1a9b6d2d250f54af14037e42b6c8fa8b8ed69c29b48e8879f3b127b3b4",
    "llm-dlc/tools/checker_source.py": "4768dd2cf7cbcdea1a8f8e35ca4e5156af64222ed1c7b8080ec2b9b57a2761a0",
    "llm-dlc/tools/project_first_evidence.py": "10132fb29b1e9e89b107060acd877469ce57aa694a1548bc784522ae59e6829d",
    "llm-dlc/tools/test_checker_source.py": "fd1d7b47cb8815ff65ddcb4e32aaf57577f1106e518eab6a92d4a61ff7c24bf2",
    "restructure.md": "1dfeeb727688d777d5195a48a476e9f3b08f5a411470558d8b0fa467c0e0f0a7"
  },
  "id": "checker-source-by-revision",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "The job runner, its cache and the evidence review ask one rule where a commit keeps the source of jvmcontract, today's folder or the planned one. Two checkers in one commit are refused. All past receipts keep their answer, and nothing has moved.",
  "title": "Find the checker's source at each job's own commit"
}
```
