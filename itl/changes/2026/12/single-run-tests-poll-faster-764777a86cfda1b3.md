# The single-run tests look for the loop's next event twenty times a second

SingleRunTest.wait in llm-dlc/tools/test_single_run.py caps the sleep of single_run.py wait at 0.05 s for the call, with the command's deadline unchanged: test_single_run.py takes 99 s where it took 164 (70 sleeps of 2 s) and test_brief_queue.py 42 s where it took 54. test_review_phase.py's own wrapper for the same is removed in favour of the helper. No product file changes; the rule is an operating note.

- [events-review-refactor-results.md](../../../../llm-dlc/loops/events-review-refactor-results.md)
- [operating-notes.md](../../../../llm-dlc/operating-notes.md)
- [test_review_phase.py](../../../../llm-dlc/tools/test_review_phase.py)
- [test_single_run.py](../../../../llm-dlc/tools/test_single_run.py)

```json
{
  "evidence": {
    "llm-dlc/loops/events-review-refactor-results.md": "2162e6d177083c05227511bc65812b82d074fab1bbab84a97b613e192b604e79",
    "llm-dlc/operating-notes.md": "bafc17c36e3ce4bf972af01f308c51e4a65f03c331edcff57df75b8af2625569",
    "llm-dlc/tools/test_review_phase.py": "6fe16bc7e9ac1be52cf9ad3a647d29da8f1e07952169d64e85ab09aa20b2b134",
    "llm-dlc/tools/test_single_run.py": "827c9e7f9be2fb3f82e3bde17cbc5aafa314d09a65c86a942604f08cf904d1a0"
  },
  "id": "single-run-tests-poll-faster",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "SingleRunTest.wait in llm-dlc/tools/test_single_run.py caps the sleep of single_run.py wait at 0.05 s for the call, with the command's deadline unchanged: test_single_run.py takes 99 s where it took 164 (70 sleeps of 2 s) and test_brief_queue.py 42 s where it took 54. test_review_phase.py's own wrapper for the same is removed in favour of the helper. No product file changes; the rule is an operating note.",
  "title": "The single-run tests look for the loop's next event twenty times a second"
}
```
