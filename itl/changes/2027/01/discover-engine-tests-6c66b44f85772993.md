# Find Rust tests in either engine workspace layout

Select the manifest in the tree being read for test inventory, cache dependencies, tier commands and evidence. Reject conflicting manifests and keep old run selectors intact. No code is relocated.

- [landings.py](../../../../factory/rules/landings.py)
- [cost_view.py](../../../../lib/tools/cost_view.py)
- [rust_test_run.py](../../../../lib/tools/rust_test_run.py)
- [test_engine_paths.py](../../../../lib/tools/test_engine_paths.py)
- [made-up-targets.json](../../../../replays/engine-tests/made-up-targets.json)

```json
{
  "evidence": {
    "factory/rules/landings.py": "ec3276a5fe31e641352682c488ceb7ffdc6875cea52a620bfadf20b13436cd40",
    "lib/tools/cost_view.py": "3753df42755af4b237673d82d3a3357242fc91928121f1ae0962a19eddd84905",
    "lib/tools/rust_test_run.py": "e68cfd44795ba22c82ee7c12cdc2d67fa791a6fe7165991b73643b198f9c3059",
    "lib/tools/test_engine_paths.py": "0282f761360be5415a22f0cba70f280cde0fca80e9f9a5bc8e72ba542041d9bc",
    "replays/engine-tests/made-up-targets.json": "ceae476e483c920a207bff14bf1fbd59db3200943b229b0e1dad897632bb1885"
  },
  "id": "discover-engine-tests",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "Select the manifest in the tree being read for test inventory, cache dependencies, tier commands and evidence. Reject conflicting manifests and keep old run selectors intact. No code is relocated.",
  "title": "Find Rust tests in either engine workspace layout"
}
```
