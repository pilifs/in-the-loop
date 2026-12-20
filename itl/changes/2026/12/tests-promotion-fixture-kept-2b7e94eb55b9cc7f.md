# The promotion tests copy the repository their first test prepared

Promotion.setUp in llm-dlc/tools/test_promotion_records.py ran a commit and a bootstrap checkpoint for each of 35 tests. The first test of a process now runs them and keeps the repository and its remote (kept, and Sandbox.prepared, in test_checkpoint.py); later tests copy that. test_promotion.py takes 27.7 s where it took 32.8, the set-up 0.7 s where it took 5.9, with the same tests passing in file order and in shuffled orders. A first and a copied fixture give the same answers. No product file changed; the practice is in the operating notes.

- [events-review-refactor-results.md](../../../../llm-dlc/loops/events-review-refactor-results.md)
- [operating-notes.md](../../../../llm-dlc/operating-notes.md)
- [test_checkpoint.py](../../../../llm-dlc/tools/test_checkpoint.py)
- [test_promotion_records.py](../../../../llm-dlc/tools/test_promotion_records.py)

```json
{
  "evidence": {
    "llm-dlc/loops/events-review-refactor-results.md": "875b61fd9e3e9ec0d5e76867e0f3c43d870e265b1d6747a45940c3df076ab23a",
    "llm-dlc/operating-notes.md": "d3658587d2b7ff60e6a0a09e3a821d1be2057471935aaa703787200e562b38ed",
    "llm-dlc/tools/test_checkpoint.py": "deb6779c9171a440e7fe829e65f65db5ba326296087be6346f523986c41fc722",
    "llm-dlc/tools/test_promotion_records.py": "80cb2c0f73dac351607f9ef1521aeb6722f8e64e65cb759920c5745849eea882"
  },
  "id": "tests-promotion-fixture-kept",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "Promotion.setUp in llm-dlc/tools/test_promotion_records.py ran a commit and a bootstrap checkpoint for each of 35 tests. The first test of a process now runs them and keeps the repository and its remote (kept, and Sandbox.prepared, in test_checkpoint.py); later tests copy that. test_promotion.py takes 27.7 s where it took 32.8, the set-up 0.7 s where it took 5.9, with the same tests passing in file order and in shuffled orders. A first and a copied fixture give the same answers. No product file changed; the practice is in the operating notes.",
  "title": "The promotion tests copy the repository their first test prepared"
}
```
