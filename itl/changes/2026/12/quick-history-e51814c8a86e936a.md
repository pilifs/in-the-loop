# Stop quick checks before lost timing data expands them

Quick runs of changed or named files check the selected timing history before starting tests, builds or replays. The runner and both Factory summaries report the affected files, estimated unknown methods and isolated recovery. A missing individual row beside valid samples still looks like ordinary discovery.

- [changes.py](../../../../factory/commands/changes.py)
- [tests.py](../../../../factory/commands/tests.py)
- [README.md](../../../../lib/README.md)
- [quick_tests.py](../../../../lib/tools/quick_tests.py)
- [test_costs.py](../../../../lib/tools/test_costs.py)
- [test_quick_history.py](../../../../lib/tools/test_quick_history.py)

```json
{
  "evidence": {
    "factory/commands/changes.py": "4ce3272c23d2d36dec8abca1b85420b81f3c24b7ff82dcc783df7b24cdfd5018",
    "factory/commands/tests.py": "cce7b6640d80c4e162aed66a011870448f73d4ca898ef71bc4d3908046e372c1",
    "lib/README.md": "3aeb05374020db833f3f66f2028dec26493fdc94f48c3b50131944c17c5f82fb",
    "lib/tools/quick_tests.py": "f150fc4f8a39834dfaf920f09b1ebd5b3ccbb7b2b289914fbb5162a558bee7d6",
    "lib/tools/test_costs.py": "c4c5ca6e41d907658e2d10ce55bf52084326c51508b67e00fd68fb4cad6d3c16",
    "lib/tools/test_quick_history.py": "6492ffbab439bac174cd454f89b354e23a5d5ef74bf2ab1df7be1097aed11458"
  },
  "id": "quick-history",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "Quick runs of changed or named files check the selected timing history before starting tests, builds or replays. The runner and both Factory summaries report the affected files, estimated unknown methods and isolated recovery. A missing individual row beside valid samples still looks like ordinary discovery.",
  "title": "Stop quick checks before lost timing data expands them"
}
```
