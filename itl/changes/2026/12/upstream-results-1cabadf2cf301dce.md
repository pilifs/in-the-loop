# Tie report readiness to the expected output in the judgment

A changed output fragment used to make an old check qualify for a report without changing the recorded proposal. The proposal now includes the exact fragment. A complete run can demonstrate an exception, while a build problem, a missing status or a malformed output cannot. The Spring Batch draft checks both calls named in its title.

- [judged_results.py](../../../../llm-dlc/tools/judged_results.py)
- [test_upstream_results.py](../../../../llm-dlc/tools/test_upstream_results.py)
- [upstream_results.py](../../../../llm-dlc/tools/upstream_results.py)
- [judgments.json](../../../../verification/projects/spring-projects/spring-batch/5367/2dd83d7342fe29e37147ecde4c389dacbdde906c-c91b8ac7b34b9738b2aba93ebe28b4024062545b/judgments.json)
- [Previous change](../../2026/12/upstream-results-5bd1b2524818d760.md)

```json
{
  "evidence": {
    "llm-dlc/tools/judged_results.py": "1264ba7e11c2682c81abcd2d846aee9ae7e439167aae65019385c304409b96c6",
    "llm-dlc/tools/test_upstream_results.py": "da08fa79960ba23dbd71bb2e5372044cf67181a802f1a17a3a5e93204f3f1d5a",
    "llm-dlc/tools/upstream_results.py": "59c5cb6b8d5692f7604ef9e948bfff7bc42950ecf84e09f602d96236044ae2a5",
    "verification/projects/spring-projects/spring-batch/5367/2dd83d7342fe29e37147ecde4c389dacbdde906c-c91b8ac7b34b9738b2aba93ebe28b4024062545b/judgments.json": "b44ef47751323056bc2be9e295f5fb6b4b8d87cc7449cc606660f684bfe10b5b"
  },
  "id": "upstream-results",
  "kind": "correction",
  "previous": "itl/changes/2026/12/upstream-results-5bd1b2524818d760.md",
  "schema": "itl-change/v1",
  "scope": "A changed output fragment used to make an old check qualify for a report without changing the recorded proposal. The proposal now includes the exact fragment. A complete run can demonstrate an exception, while a build problem, a missing status or a malformed output cannot. The Spring Batch draft checks both calls named in its title.",
  "title": "Tie report readiness to the expected output in the judgment"
}
```
