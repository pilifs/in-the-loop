# A test run from before a move can be read after it

test guards, test named, test compare and test handoff read a moved test at its earlier place in the named commit. Same bytes, tier, packages and one registration. Nothing moved.

- [guard_evidence.py](../../../../lib/tools/guard_evidence.py)
- [test_named_tests.py](../../../../lib/tools/test_named_tests.py)

```json
{
  "evidence": {
    "lib/tools/guard_evidence.py": "ab0ff62b7b13acfa3c5e310e188094d1dba3b39e5f3fc82ab155e629b69568c3",
    "lib/tools/test_named_tests.py": "79b3571fb43c86fe7011b008bacb38eb5bb5aafdf4fc309cc6b855507b1da4b9"
  },
  "id": "runs-before-a-move",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "test guards, test named, test compare and test handoff read a moved test at its earlier place in the named commit. Same bytes, tier, packages and one registration. Nothing moved.",
  "title": "A test run from before a move can be read after it"
}
```
