# Avoid serializing each declared case twice during comparison

For 8,192 overlapping cases, comparing two declared answers after relabeling took 5.6 ms versus 56 ms in the previous implementation. The result still checks canonical JSON for structured values and custom details. Timings exclude replay and source checks.

- [itl_support.py](../../../../engine/python/itl_support.py)
- [test_support.py](../../../../engine/python/test_support.py)
- [getintheloop-questions-north-star-results.md](../../../../llm-dlc/loops/getintheloop-questions-north-star-results.md)

```json
{
  "brief": "getintheloop-questions-north-star",
  "evidence": {
    "engine/python/itl_support.py": "d9f894d687016d4917c11d4d51c96851544aaf28faa9345dc5438d7a6959c5ce",
    "engine/python/test_support.py": "88b1b0911402c2c0af00e91907591980621fdf4f97d8cf477db13dbc534bdea8",
    "llm-dlc/loops/getintheloop-questions-north-star-results.md": "4bcf6bb1c432ae9c773cea9d859103ed253eab4dd73c2d56dd6f4c6b1f316812"
  },
  "id": "faster-support-comparison",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "For 8,192 overlapping cases, comparing two declared answers after relabeling took 5.6 ms versus 56 ms in the previous implementation. The result still checks canonical JSON for structured values and custom details. Timings exclude replay and source checks.",
  "title": "Avoid serializing each declared case twice during comparison"
}
```
