# Require both ignored TLC tests in the example verification job

A Cargo filter can return success with both tests ignored. The job preview selects them and requires two executions. Example 146 now points to the actual election model and distinguishes its TLC answer from the contract change. Build help separates inspection, rendering and execution.

- [README.md](../../../../examples/README.md)
- [build.py](../../../../examples/tools/build.py)
- [test_build.py](../../../../examples/tools/test_build.py)
- [validate_example.py](../../../../examples/tools/validate_example.py)
- [README.md](../../../../verification/README.md)

```json
{
  "brief": "itl-documentation-north-star",
  "evidence": {
    "examples/README.md": "3cba3f69ba50cd017379a0d9783173e15f0d9012b643f7ca54f9a22e560f97ad",
    "examples/tools/build.py": "cb32ba06895bd1359100845167668b503a86baf295e64db13886bd5fd80a949c",
    "examples/tools/test_build.py": "329de4ad9e3ba7fa2a4436c5595e6e0601e9bf573bd482fafaaabeca7a41ee09",
    "examples/tools/validate_example.py": "6b86d0864ea52de47ec6eeed233433303ebdff74f914d4a828a80091a381e6b3",
    "verification/README.md": "6abc94a2f7ea8e8f6106f75a197178f8eee1272680ef1dd6e15d73558cc80d4e"
  },
  "id": "verification-examples",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "A Cargo filter can return success with both tests ignored. The job preview selects them and requires two executions. Example 146 now points to the actual election model and distinguishes its TLC answer from the contract change. Build help separates inspection, rendering and execution.",
  "title": "Require both ignored TLC tests in the example verification job"
}
```
