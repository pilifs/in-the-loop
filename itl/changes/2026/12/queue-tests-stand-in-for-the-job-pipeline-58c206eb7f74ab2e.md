# The queue tests' world has a job queue of its own: no test reads the real checkout's pipeline view

World.setUp in llm-dlc/tools/test_queue_kinds.py stands in for jobs/setup.py's queue_view (an empty view) and pipeline (raises, naming its arguments). Two tests of test_round_handoff.py ran the real repository's pipeline.py view three times, 7.6 to 7.9 s and 2.7 GB a call, for an answer nobody read; the file takes 21.9 s where it took 58.2, same 116 tests. One test pins it. The rule is in the operating notes.

- [events-review-refactor-results.md](../../../../llm-dlc/loops/events-review-refactor-results.md)
- [operating-notes.md](../../../../llm-dlc/operating-notes.md)
- [test_queue_kinds.py](../../../../llm-dlc/tools/test_queue_kinds.py)

```json
{
  "evidence": {
    "llm-dlc/loops/events-review-refactor-results.md": "5e9744ec7fc29e05e630801c82f54c88d475e44496118fae20f55851e64f2655",
    "llm-dlc/operating-notes.md": "068f57ec9e6100a6ac4f38ab14001103b02dbc7755a65b009b145eb6424f9859",
    "llm-dlc/tools/test_queue_kinds.py": "d93c831aee56e0a86793a3f6414dbd6c081067d22584e536df185c575df1bc6b"
  },
  "id": "queue-tests-stand-in-for-the-job-pipeline",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "World.setUp in llm-dlc/tools/test_queue_kinds.py stands in for jobs/setup.py's queue_view (an empty view) and pipeline (raises, naming its arguments). Two tests of test_round_handoff.py ran the real repository's pipeline.py view three times, 7.6 to 7.9 s and 2.7 GB a call, for an answer nobody read; the file takes 21.9 s where it took 58.2, same 116 tests. One test pins it. The rule is in the operating notes.",
  "title": "The queue tests' world has a job queue of its own: no test reads the real checkout's pipeline view"
}
```
