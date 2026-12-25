# Reuse Java fixture compilation across quick checker tests

The Rust integration tests can reuse successful Java compilations during quick checks. The ordinary compiler still handles uncertain inputs, independent compilation controls and full runs.

- [javac_cache.py](../../../../lib/tools/javac_cache.py)
- [rust_test_run.py](../../../../lib/tools/rust_test_run.py)
- [test_javac_cache.py](../../../../lib/tools/test_javac_cache.py)

```json
{
  "evidence": {
    "lib/tools/javac_cache.py": "6b1e700cf5caabbc610037f96cc5fd1731a098d12f79c531b8c6d27d40086bd2",
    "lib/tools/rust_test_run.py": "e8505c192f8186c5b8802374a7b4ed79bd3c32b14df24393eaa1ced0220c3f56",
    "lib/tools/test_javac_cache.py": "47106161a8759381bec6390c69c26c154b9f6bb6aa386fb9d742b2d78d465d39"
  },
  "id": "quick-javac",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "The Rust integration tests can reuse successful Java compilations during quick checks. The ordinary compiler still handles uncertain inputs, independent compilation controls and full runs.",
  "title": "Reuse Java fixture compilation across quick checker tests"
}
```
