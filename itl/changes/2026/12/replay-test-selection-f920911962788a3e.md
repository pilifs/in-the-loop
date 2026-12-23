# Keep quick-test exclusions local to one test run

An inherited quick-test filter could make an unrelated failure disappear from a whole run. Apply only explicitly selected exclusions, handle malformed local timing hints as unknown, and keep the full requested tier for proof and unit checks.

- [quick_tests.py](../../../../lib/tools/quick_tests.py)
- [run_evidence.py](../../../../lib/tools/run_evidence.py)
- [test_costs.py](../../../../lib/tools/test_costs.py)
- [test_quick_tests.py](../../../../lib/tools/test_quick_tests.py)
- [unittest_evidence.py](../../../../lib/tools/unittest_evidence.py)

```json
{
  "evidence": {
    "lib/tools/quick_tests.py": "2cc6bcba81fb4e1cf93a4bb6b0d01c4bf86edf978a2da6fd2ce74e5e2f1780f3",
    "lib/tools/run_evidence.py": "3502b6585ad9b30e6e4a0133077c8d32c71175ba96b3e7e04eb5bdc223bab30f",
    "lib/tools/test_costs.py": "06d6b056fb06bdf25a7ec14d21250ef3bb26407940f6c0887e8e006183fd91f9",
    "lib/tools/test_quick_tests.py": "6515addb3f464736153e573072d704412bacac5c33efc5e4dd9d43fcbc0690ed",
    "lib/tools/unittest_evidence.py": "7d73ba1ba4bac3e70dc72c2194470677070dac0621ce419698e896cd2914bc5e"
  },
  "id": "replay-test-selection",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "An inherited quick-test filter could make an unrelated failure disappear from a whole run. Apply only explicitly selected exclusions, handle malformed local timing hints as unknown, and keep the full requested tier for proof and unit checks.",
  "title": "Keep quick-test exclusions local to one test run"
}
```
