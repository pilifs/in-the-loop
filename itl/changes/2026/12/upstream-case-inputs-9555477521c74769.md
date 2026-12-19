# Trace changed inputs behind a saved case

Compare the dependencies of two replayed readings. An unchanged version can hide a new dependency and a revised candidate can leave a panel assignment intact.

- [itl_catalog.py](../../../../engine/python/itl_catalog.py)
- [itl_inference.py](../../../../engine/python/itl_inference.py)
- [itl_questions.py](../../../../engine/python/itl_questions.py)
- [getintheloop-questions-north-star-results.md](../../../../llm-dlc/loops/getintheloop-questions-north-star-results.md)

```json
{
  "brief": "getintheloop-questions-north-star",
  "evidence": {
    "engine/python/itl_catalog.py": "56ae5a8bf08b4e332cbb8d19a64d6c75a10112922642ea45858fe3e493194b37",
    "engine/python/itl_inference.py": "ebffd7d62da184b096fdbb75be3becf9a647c9b2d9f4ac917cebc89cd12991c9",
    "engine/python/itl_questions.py": "3bbfd91219a3a3b561e95bcad054b75fe4cdff6c46d85401f8ce9177291e51ad",
    "llm-dlc/loops/getintheloop-questions-north-star-results.md": "c20e1f62dac92e80854d1012e1e345d1bdf2fbd22148cdc447a900ade9afa5d9"
  },
  "id": "upstream-case-inputs",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "Compare the dependencies of two replayed readings. An unchanged version can hide a new dependency and a revised candidate can leave a panel assignment intact.",
  "title": "Trace changed inputs behind a saved case"
}
```
