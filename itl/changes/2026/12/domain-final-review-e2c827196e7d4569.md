# Give the original domain agent one final pass on review fixes

The queue returns changes beyond review notes and generated traces to the implementing conversation, then lands the combined work once. An unavailable session or failed final turn produces a warning.

- [brief_queue.py](../../../../llm-dlc/tools/brief_queue.py)
- [final_review.py](../../../../llm-dlc/tools/final_review.py)
- [test_review_phase.py](../../../../llm-dlc/tools/test_review_phase.py)
- [writer_runs.py](../../../../llm-dlc/tools/writer_runs.py)

```json
{
  "evidence": {
    "llm-dlc/tools/brief_queue.py": "7783be5cd5dc50a544dfcebe1f517f7805cd11569ffc74d8c1d793cdfa433a7b",
    "llm-dlc/tools/final_review.py": "adf61ca6f27578961ec2cfee721a494edab6c2bc32deecc85f59c3a1681c5a82",
    "llm-dlc/tools/test_review_phase.py": "bc62167c1c161e177ba2b17c7d1a566b581321308ab653a35eb7a27b8ee3e0c9",
    "llm-dlc/tools/writer_runs.py": "fc193e591e60b7b89c395219b2fcd9193c7ee65bf70919429c0647cf46e1a25e"
  },
  "id": "domain-final-review",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "The queue returns changes beyond review notes and generated traces to the implementing conversation, then lands the combined work once. An unavailable session or failed final turn produces a warning.",
  "title": "Give the original domain agent one final pass on review fixes"
}
```
