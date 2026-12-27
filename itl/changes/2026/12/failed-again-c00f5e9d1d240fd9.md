# Follow first-attempt Python failures into a second test run

A maintainer can compare a failed case with a later selection by exact target and case name. The report separates missing targets, absent methods, retries and incomplete evidence while showing changed trees and profiles. It starts no work and clears no investigation.

- [tests.py](../../../../factory/commands/tests.py)
- [README.md](../../../../lib/README.md)
- [failed_again.py](../../../../lib/tools/failed_again.py)
- [guard_evidence.py](../../../../lib/tools/guard_evidence.py)
- [test_failed_again.py](../../../../lib/tools/test_failed_again.py)

```json
{
  "evidence": {
    "factory/commands/tests.py": "b210ec5f9b69ec600738c2101bc48bb98cddbc3b731a7ae1e7add5dfa114e395",
    "lib/README.md": "c14874fccd337869c48a659c4fbc04540d359f40fa256ae6d9e5d7f604bb5372",
    "lib/tools/failed_again.py": "f643f1ca9d79b88cd9d4e60911554c5dcc532eaac511aef66b42a0dcdce99fe7",
    "lib/tools/guard_evidence.py": "8051c96dcdf3972ad9ff39edf17820e6ab4e714392d83a37a288360875c9b4ef",
    "lib/tools/test_failed_again.py": "bb86dc36841635d44161b442d45f27c659250d58a0036020f565e47f68a12964"
  },
  "id": "failed-again",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "A maintainer can compare a failed case with a later selection by exact target and case name. The report separates missing targets, absent methods, retries and incomplete evidence while showing changed trees and profiles. It starts no work and clears no investigation.",
  "title": "Follow first-attempt Python failures into a second test run"
}
```
