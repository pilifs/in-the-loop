# Run only the tests that use a change directly before a commit

run --changed takes the test files that changed, import a changed module or name a changed file. The tests that reach a change through other modules run once, before the finished work lands, with --indirect.

- [CLAUDE.md](../../../../CLAUDE.md)
- [test_changed_selection.py](../../../../lib/tools/test_changed_selection.py)
- [test_costs.py](../../../../lib/tools/test_costs.py)
- [operating-notes.md](../../../../llm-dlc/operating-notes.md)

```json
{
  "evidence": {
    "CLAUDE.md": "530f22701c1085b609c5127446b655f2d2252d1ac54a74e9713c252968718fca",
    "lib/tools/test_changed_selection.py": "90b1e81a0e9c5a8c529d4d8c3ab3aebfe24faa587857853de89dc0001723fc6b",
    "lib/tools/test_costs.py": "0116ddb77afd1c3a423326ccaa879ae9182a169c7f2aa9cb0919ce9bdd43973d",
    "llm-dlc/operating-notes.md": "b275a521843e957b621f4ad0dd84a078ce154cbf3ea5b0aba81d84fe84b9d03b"
  },
  "id": "direct-tests-before-commit",
  "kind": "decision",
  "schema": "itl-change/v1",
  "scope": "run --changed takes the test files that changed, import a changed module or name a changed file. The tests that reach a change through other modules run once, before the finished work lands, with --indirect.",
  "title": "Run only the tests that use a change directly before a commit"
}
```
