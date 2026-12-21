# Preserve ordered counterexamples when reducing runner and publisher histories

A single Rust reducer covers typed inputs and retains the first witness for each category with its whole group. The script adapters preserve both pinned regression formats.

- [regression.rs](../../../../engine/examples/regression.rs)
- [cover.rs](../../../../engine/src/cover.rs)
- [regression.rs](../../../../engine/src/cover/regression.rs)
- [event_engine.rs](../../../../lib/tests/event_engine.rs)
- [getintheloop-north-star-2-results.md](../../../../llm-dlc/loops/getintheloop-north-star-2-results.md)
- [control_cases.py](../../../../llm-dlc/tools/loop_review/control_cases.py)
- [corpus.py](../../../../llm-dlc/tools/loop_review/corpus.py)
- [runner_case.py](../../../../llm-dlc/tools/loop_review/runner_case.py)
- [test_loop_selection.py](../../../../llm-dlc/tools/test_loop_selection.py)

```json
{
  "brief": "getintheloop-north-star-2",
  "evidence": {
    "engine/examples/regression.rs": "e8ee52f7bafd365aa93a77617c7d888b790eb5b1faf10ca9ea57aff51919c31e",
    "engine/src/cover.rs": "b1797541990503429d511196be179a23a07f1bb317a1838aac1b6b4afa7f7ecc",
    "engine/src/cover/regression.rs": "15e374d011792a652f7749a8f1ae58f1c4dc2325d331d16d54b7f78798f41c99",
    "lib/tests/event_engine.rs": "d90c2dab2c922d6673d045a89f0520b0bb781e363d8159e0f49067957327b739",
    "llm-dlc/loops/getintheloop-north-star-2-results.md": "e03308aa00c0794d0e40b56096007d8edc44fbf284db0bc719aebf861ac0fba8",
    "llm-dlc/tools/loop_review/control_cases.py": "95ac65e2bf8a79e684414bee9f652464e4aea22e6a632b0077f06611788dd9cb",
    "llm-dlc/tools/loop_review/corpus.py": "7e10b9b41758e74e96ecd0e72fbc7612b4aead6095c435a99c3f5312d9ea227a",
    "llm-dlc/tools/loop_review/runner_case.py": "fd55c0df9aa653c9b7eade845c8ac3f3c3569ea28246661618bab48127d425dd",
    "llm-dlc/tools/test_loop_selection.py": "4aa29c41104f53b08f094cb2bdd4a4180914e9badef17e074861574c3f3cde8b"
  },
  "id": "shared-regression-selection",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "A single Rust reducer covers typed inputs and retains the first witness for each category with its whole group. The script adapters preserve both pinned regression formats.",
  "title": "Preserve ordered counterexamples when reducing runner and publisher histories"
}
```
