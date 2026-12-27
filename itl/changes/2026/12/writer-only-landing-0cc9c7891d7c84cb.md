# Retire the checkout commit for review candidates

The canonical writer generates the candidate page from the admitted revision. The unused checkout commit and its dirty-file handling are gone. Manual rendering still reports stale pages and lists usable findings alongside malformed reviews.

- [review_candidates.py](../../../../llm-dlc/tools/review_candidates.py)
- [test_review_candidates.py](../../../../llm-dlc/tools/test_review_candidates.py)
- [Previous change](../../2026/12/writer-only-landing-6c30900d50101e73.md)

```json
{
  "evidence": {
    "llm-dlc/tools/review_candidates.py": "09911a1f026b2211a1f818ab54c9b89f07761bc68858e33ff99890f02cd6bb63",
    "llm-dlc/tools/test_review_candidates.py": "56f356d72d91efb6c8aba56206d9c079052902649c588be2532d0a84bc2e2273"
  },
  "id": "writer-only-landing",
  "kind": "decision",
  "previous": "itl/changes/2026/12/writer-only-landing-6c30900d50101e73.md",
  "schema": "itl-change/v1",
  "scope": "The canonical writer generates the candidate page from the admitted revision. The unused checkout commit and its dirty-file handling are gone. Manual rendering still reports stale pages and lists usable findings alongside malformed reviews.",
  "title": "Retire the checkout commit for review candidates"
}
```
