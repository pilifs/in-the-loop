# Run every test once when a file is divided

An empty group could run the whole file again. A new test could also repeat its class setup in another process. Discard empty groups and keep untimed methods with their class.

- [quick_tests.py](../../../../lib/tools/quick_tests.py)
- [test_quick_tests.py](../../../../lib/tools/test_quick_tests.py)
- [unittest_evidence.py](../../../../lib/tools/unittest_evidence.py)

```json
{
  "evidence": {
    "lib/tools/quick_tests.py": "77377703ef9dd17165ce8e0cb3902fb738f367c28fee047d721d5e17a4bb2044",
    "lib/tools/test_quick_tests.py": "f58abbce23e48984d657c01ae07ab10b4270c0f295d8f9ff579f52c4abfc9591",
    "lib/tools/unittest_evidence.py": "71c3fc65514a50efc8794c4115be7903e3f039454deff8a8cde7b6815275587f"
  },
  "id": "split-test-coverage",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "An empty group could run the whole file again. A new test could also repeat its class setup in another process. Discard empty groups and keep untimed methods with their class.",
  "title": "Run every test once when a file is divided"
}
```
