# Share recorded job membership across identical results trees

Resolve results folders with a batched Git query and retain up to 256 trees in a separate cache. Choose the owning commit afresh with canonical precedence, protect current trees from eviction and retain only visible heads in the runner. Failed lookups fall back to a direct listing. Admission, reservation and step clocks are unchanged.

- [pipeline.py](../../../../jobs/pipeline.py)
- [test_view.py](../../../../jobs/test_view.py)
- [capacity_versions.py](../../../../llm-dlc/tools/loop_review/capacity_versions.py)

```json
{
  "evidence": {
    "jobs/pipeline.py": "a459d0bc1f0f061904100c45c7a3cd1360fefdc65efd7a2f7fbba5f2220a45a1",
    "jobs/test_view.py": "dda660c2005ac43028f387221aac5a6209ffbf3c184aa080606f800a895e3fd3",
    "llm-dlc/tools/loop_review/capacity_versions.py": "1e89b5702a8cc41cf5feace620cc1f6adee900db8f64e3240a5c8fd73a8b9651"
  },
  "id": "results-tree-cache",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "Resolve results folders with a batched Git query and retain up to 256 trees in a separate cache. Choose the owning commit afresh with canonical precedence, protect current trees from eviction and retain only visible heads in the runner. Failed lookups fall back to a direct listing. Admission, reservation and step clocks are unchanged.",
  "title": "Share recorded job membership across identical results trees"
}
```
