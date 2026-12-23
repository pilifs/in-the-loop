# Check that replacement tests are independent

Require disjoint executed tests and a passing baseline when comparing candidate tests with retained ones. Stop on an untested function name, a timeout or incomplete results. Report only completed tests and the changes they caught.

- [README.md](../../../../lib/README.md)
- [replay.py](../../../../lib/tools/replay.py)
- [test_replay.py](../../../../lib/tools/test_replay.py)

```json
{
  "evidence": {
    "lib/README.md": "91486107dbe66c2197ba5941200ab9151c8bc3f391ff7078a4eff1226dd1ff11",
    "lib/tools/replay.py": "98820ae5beecb7a96eea09f75b107add2d238fbe00f0727fe256af7061a3b5b1",
    "lib/tools/test_replay.py": "fa9aa8c09fd56ddd6c505495001def39de97fba1e4eaf253990a3d1a9c8276d7"
  },
  "id": "replay-compare-distinct-tests",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "Require disjoint executed tests and a passing baseline when comparing candidate tests with retained ones. Stop on an untested function name, a timeout or incomplete results. Report only completed tests and the changes they caught.",
  "title": "Check that replacement tests are independent"
}
```
