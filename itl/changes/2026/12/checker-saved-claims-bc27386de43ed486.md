# Cover exception boundaries and competing Java defaults

A separately compiled interface introduces a conflict after its receiver is built. Saved JVM answers also cover array bounds, array store types, negative sizes and integer overflow.

- [Slips.java](../../../../lib/benchmark/recorded/Slips.java)
- [cases.json](../../../../lib/benchmark/recorded/cases.json)
- [recorded_claims.rs](../../../../lib/tests/recorded_claims.rs)
- [record_checker_cases.py](../../../../lib/tools/record_checker_cases.py)
- [Previous change](../../2026/12/checker-saved-claims-a6527a2766fc0122.md)

```json
{
  "evidence": {
    "lib/benchmark/recorded/Slips.java": "652b07d7d5ff793d453ed9e04466980c0e7adc9a5bd79de7b2c0ce46f81a3cf5",
    "lib/benchmark/recorded/cases.json": "0a7ebd13e6ef5c61429dccdcb4e5eeeedfc26cb932ec7f64e38de4ea843fcd3f",
    "lib/tests/recorded_claims.rs": "8b6891980df6335a5d0108bf13cd6ac8e1f9aed9176b5777a5077185f224bc7b",
    "lib/tools/record_checker_cases.py": "0aae726afcfc9c928e16b40a2cbd6f47c1d0388c91f8e258d69a81bcba1268c5"
  },
  "id": "checker-saved-claims",
  "kind": "capability",
  "previous": "itl/changes/2026/12/checker-saved-claims-a6527a2766fc0122.md",
  "schema": "itl-change/v1",
  "scope": "A separately compiled interface introduces a conflict after its receiver is built. Saved JVM answers also cover array bounds, array store types, negative sizes and integer overflow.",
  "title": "Cover exception boundaries and competing Java defaults"
}
```
