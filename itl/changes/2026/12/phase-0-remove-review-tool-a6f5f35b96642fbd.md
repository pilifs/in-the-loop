# Remove the offline review tool and the recording of retired rounds

Phase 0 starts by deleting. The tool that replayed recorded work under changed rules and the code that recorded retired rounds are gone, about 45,000 lines of code and tests. Nothing in daily use called them. The recorded rounds stay readable as files, and reopening kept pull requests still works. The Rust code that only the review tool called stays for now.

- [test_runner_rules.py](../../../../jobs/test_runner_rules.py)
- [retired.md](../../../../llm-dlc/retired.md)
- [local_tree.py](../../../../llm-dlc/tools/local_tree.py)

```json
{
  "evidence": {
    "jobs/test_runner_rules.py": "6dcad2ad953a16914ad6c20cd687081b62dd51d34b405f4c9ddc1ba2eab684a2",
    "llm-dlc/retired.md": "96b7950816f33f6ac13f370b9a01f3d5b7adb4e05214eee4a98327e7ebd39f35",
    "llm-dlc/tools/local_tree.py": "a5fe03a9b4a92eb4d55fb7e60651edb515aa681560477509aa2d707ab1d872c0"
  },
  "id": "phase-0-remove-review-tool",
  "kind": "decision",
  "schema": "itl-change/v1",
  "scope": "Phase 0 starts by deleting. The tool that replayed recorded work under changed rules and the code that recorded retired rounds are gone, about 45,000 lines of code and tests. Nothing in daily use called them. The recorded rounds stay readable as files, and reopening kept pull requests still works. The Rust code that only the review tool called stays for now.",
  "title": "Remove the offline review tool and the recording of retired rounds"
}
```
