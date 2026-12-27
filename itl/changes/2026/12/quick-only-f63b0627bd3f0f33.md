# Check a quick-only selection immediately before launch

A preview and a test invocation can draw different methods. The optional safeguard checks the actual Python selection and refuses an unresolved or slow choice before starting the test workload.

- [quick_tests.py](../../../../lib/tools/quick_tests.py)
- [test_costs.py](../../../../lib/tools/test_costs.py)
- [test_quick_only.py](../../../../lib/tools/test_quick_only.py)

```json
{
  "evidence": {
    "lib/tools/quick_tests.py": "1c4e4595273313474fed29eb9bfd6b6f2c30b79d2828bde390c050f8f228a318",
    "lib/tools/test_costs.py": "3c022becb5c660d7a73cd1b9e96c89691755808c20a1a19fc1b748a1fd6f1028",
    "lib/tools/test_quick_only.py": "b8ef9270d2e2f669819bd4026568af623616063ee078744c13ddee23244a23bf"
  },
  "id": "quick-only",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "A preview and a test invocation can draw different methods. The optional safeguard checks the actual Python selection and refuses an unresolved or slow choice before starting the test workload.",
  "title": "Check a quick-only selection immediately before launch"
}
```
