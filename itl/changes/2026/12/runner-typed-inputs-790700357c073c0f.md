# Keep integer and floating-point runner inputs distinct

Earlier exchanges omitted some argument types. Reopening a signed test-only comparison left 372 jobs unassessed. A fresh challenge exposed 360 changed warnings in a deliberately faulty implementation.

- [getintheloop-north-star-results.md](../../../../llm-dlc/loops/getintheloop-north-star-results.md)
- [implementation.py](../../../../llm-dlc/tools/loop_review/implementation.py)
- [witness.md](../../../../llm-dlc/tools/loop_review/witness.md)

```json
{
  "brief": "getintheloop-north-star",
  "evidence": {
    "llm-dlc/loops/getintheloop-north-star-results.md": "3754b01968c7c0104d1469db070ae33e4d4d11f901bd2120c5b06b2034927543",
    "llm-dlc/tools/loop_review/implementation.py": "b0e3a889e01d5b14ac713ee0c8666c6fd31b33abaadab1c83b3417598ecb24e2",
    "llm-dlc/tools/loop_review/witness.md": "a74797616a93ae2145b7a6223bbd2769d3e00c3e237c5b745b7a5c3e1c1c520f"
  },
  "id": "runner-typed-inputs",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "Earlier exchanges omitted some argument types. Reopening a signed test-only comparison left 372 jobs unassessed. A fresh challenge exposed 360 changed warnings in a deliberately faulty implementation.",
  "title": "Keep integer and floating-point runner inputs distinct"
}
```
