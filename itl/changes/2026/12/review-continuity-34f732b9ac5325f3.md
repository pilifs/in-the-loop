# Keep stop evidence separate from a reviewer's latest report

Show both a blocker and an active stop. Keep changes to incomplete evidence visible under partial rosters, and leave a contradicted range with the worker for checking before a review return.

- [pair_updates.py](../../../../factory/rules/pair_updates.py)
- [pairs.py](../../../../factory/rules/pairs.py)
- [review_continuity.py](../../../../factory/rules/review_continuity.py)
- [pair_review.py](../../../../factory/services/pair_review.py)
- [test_review_continuity.py](../../../../factory/test_review_continuity.py)
- [review-continuity-results.md](../../../../llm-dlc/loops/review-continuity-results.md)
- [Previous change](../../2026/12/review-continuity-7dd001d1d6c9cc21.md)

```json
{
  "evidence": {
    "factory/rules/pair_updates.py": "de4fbcefd70423a36e7e695f04db2f7543ab1149ac5d908ff715415c17b37ee4",
    "factory/rules/pairs.py": "94cf4d04c5cfb24fe279f72302089b3e10f471f314346927064ffa7303c6545a",
    "factory/rules/review_continuity.py": "14c2a30f4c5abe7488feaf1685602e413d40eb56bb82b734a426a85cdfa5e094",
    "factory/services/pair_review.py": "88fb9662be92ac88c9ec534be063e4eb9d5ec3d004aa404d374223e8892c9f33",
    "factory/test_review_continuity.py": "da8a3772eacef15545237e50050b2b7a2b32eab4e9d119a5830ae059bad0be1d",
    "llm-dlc/loops/review-continuity-results.md": "4444b7fb0e8e23c097657eac6298e48eb5b7991a4d67caea9736f7459ff6e6bb"
  },
  "id": "review-continuity",
  "kind": "correction",
  "previous": "itl/changes/2026/12/review-continuity-7dd001d1d6c9cc21.md",
  "schema": "itl-change/v1",
  "scope": "Show both a blocker and an active stop. Keep changes to incomplete evidence visible under partial rosters, and leave a contradicted range with the worker for checking before a review return.",
  "title": "Keep stop evidence separate from a reviewer's latest report"
}
```
