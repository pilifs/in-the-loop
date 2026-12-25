# Check saved JVM answers in one native replay

The checker compares property and regression verdicts with the saved benchmark answers. It also checks concrete JVM results for values, claims, loops and earlier wrong answers.

- [cases.json](../../../../lib/benchmark/recorded/cases.json)
- [recorded_claims.rs](../../../../lib/tests/recorded_claims.rs)
- [record_checker_cases.py](../../../../lib/tools/record_checker_cases.py)

```json
{
  "evidence": {
    "lib/benchmark/recorded/cases.json": "a46f221a9e398fda733620bc049f2db22a5963ca85bc9af6620fdeefde5c3cd6",
    "lib/tests/recorded_claims.rs": "53222c4f05430238fff1e492f480369ed6816ee40718afae60e312c0e31d780d",
    "lib/tools/record_checker_cases.py": "62358636f6608336b6da7e4087f43cfe8086ba93f4d3fde63b379b224fb7d027"
  },
  "id": "checker-saved-claims",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "The checker compares property and regression verdicts with the saved benchmark answers. It also checks concrete JVM results for values, claims, loops and earlier wrong answers.",
  "title": "Check saved JVM answers in one native replay"
}
```
