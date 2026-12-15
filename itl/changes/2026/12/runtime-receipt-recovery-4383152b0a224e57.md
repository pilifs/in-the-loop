# Reopen reassessments that registered a runtime by key

The publisher verifies the original runtime and resolver against the pinned comparison before rebuilding a review. This lets the JUnit 6046 assessment reopen without changing its executed plan or its recorded observations.

- [project_review.py](../../../../llm-dlc/tools/project_review.py)
- [review_preparation.py](../../../../llm-dlc/tools/review_preparation.py)
- [writer_reviews.py](../../../../llm-dlc/tools/writer_reviews.py)

```json
{
  "evidence": {
    "llm-dlc/tools/project_review.py": "4e70510cb243489338323365a10c3345abaa9afd6d061295f4fbcb33f6ff9964",
    "llm-dlc/tools/review_preparation.py": "4ccbe83f6270633ee2abfdad17bdb9684299377238124333acce40403b1633c1",
    "llm-dlc/tools/writer_reviews.py": "36caef047049e2cc1deeaaeee2933a8f6e32e941d84ae5abcc15095c73993753"
  },
  "id": "runtime-receipt-recovery",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "The publisher verifies the original runtime and resolver against the pinned comparison before rebuilding a review. This lets the JUnit 6046 assessment reopen without changing its executed plan or its recorded observations.",
  "title": "Reopen reassessments that registered a runtime by key"
}
```
