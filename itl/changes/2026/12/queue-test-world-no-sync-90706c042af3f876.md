# The queue tests' made-up checkout is not synced to the disk

World.setUp in llm-dlc/tools/test_queue_kinds.py replaces os.fsync for each test; the five test files built on it pass the same tests (test_round_handoff.py 221 s to 54 s, test_forked_proving.py 86.5 s to 5.7 s). The one test of test_worker_view.py that stubbed it for itself no longer needs to. No product file changes; the rule is an operating note.

- [events-review-refactor-results.md](../../../../llm-dlc/loops/events-review-refactor-results.md)
- [operating-notes.md](../../../../llm-dlc/operating-notes.md)
- [test_queue_kinds.py](../../../../llm-dlc/tools/test_queue_kinds.py)
- [test_worker_view.py](../../../../llm-dlc/tools/test_worker_view.py)

```json
{
  "evidence": {
    "llm-dlc/loops/events-review-refactor-results.md": "1818068906b6bd8b8d38466be29c557bb5a6ceb3984bf2a37d2678d4a56e84c9",
    "llm-dlc/operating-notes.md": "3a26ac55af5219618d630ecc7707b192a619ec7f140008b9af52985a4841b243",
    "llm-dlc/tools/test_queue_kinds.py": "5652d2762870fb275c8a7624c8ffdf12c7dd9a038bc2879745ea97432fa63dbf",
    "llm-dlc/tools/test_worker_view.py": "becde46ff4df4f52bcde8483032e2180302a696b4266a11872e7724da2e1709d"
  },
  "id": "queue-test-world-no-sync",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "World.setUp in llm-dlc/tools/test_queue_kinds.py replaces os.fsync for each test; the five test files built on it pass the same tests (test_round_handoff.py 221 s to 54 s, test_forked_proving.py 86.5 s to 5.7 s). The one test of test_worker_view.py that stubbed it for itself no longer needs to. No product file changes; the rule is an operating note.",
  "title": "The queue tests' made-up checkout is not synced to the disk"
}
```
