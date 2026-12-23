# Keep validated paths when the writer receives an iterator

Validating a stream of names and then traversing it again returned an empty scope. The shared helper now collects each path as it validates it. A test checks sorted unique paths and rejection of an invalid later entry.

- [refs.py](../../../../factory/base/refs.py)
- [test_base.py](../../../../factory/test_base.py)

```json
{
  "evidence": {
    "factory/base/refs.py": "65aa9e261010068e81d51aaa07bf16deb1717ca525fb5e5a684a8278adc5eb98",
    "factory/test_base.py": "9318d7b893dda8fe702db83dbb32fb66016c1beff83f4663de348e297d1dd5c7"
  },
  "id": "factory-path-iterator",
  "kind": "regression",
  "schema": "itl-change/v1",
  "scope": "Validating a stream of names and then traversing it again returned an empty scope. The shared helper now collects each path as it validates it. A test checks sorted unique paths and rejection of an invalid later entry.",
  "title": "Keep validated paths when the writer receives an iterator"
}
```
