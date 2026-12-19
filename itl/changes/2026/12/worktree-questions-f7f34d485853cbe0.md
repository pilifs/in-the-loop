# Discover and replay questions in one worktree catalog

The offline ITL catalog lists inert declarations, traces a recorded input and compares ordered measurements over pinned Java and Pelican inventories. A reader can try a local copy, inspect a scoped diff and replay an answer with separately supplied evidence. The catalog never invokes project code or the live factory.

- [README.md](../../../../engine/cli/README.md)
- [catalog.rs](../../../../engine/cli/src/catalog.rs)
- [adoption.rs](../../../../engine/cli/tests/adoption.rs)
- [itl_catalog.py](../../../../engine/python/itl_catalog.py)
- [itl_questions.py](../../../../engine/python/itl_questions.py)
- [itl_workspace.py](../../../../engine/python/itl_workspace.py)
- [test_catalog.py](../../../../engine/python/test_catalog.py)

```json
{
  "evidence": {
    "engine/cli/README.md": "7a0d1a20b583562fb1c24de5865e893ec56f6fc3977a53e6cfdd8cca2b9b9157",
    "engine/cli/src/catalog.rs": "ce5d7e2f49152d936e6f77389ad9ebac3cc6ec3a32e753f5e377107a55f2e6a0",
    "engine/cli/tests/adoption.rs": "4393ff81ec8caf72a1c33a1d030d08143baf123bb1027c1ad46b0460e460e9b9",
    "engine/python/itl_catalog.py": "ca5f209d4b1fa5f519dd841ae1d405fba9d9a9a1a9736da2743d7e8cc281fe41",
    "engine/python/itl_questions.py": "a6e6c8ec64ea3ba578dc0d7c3883c1f36772340fd113e29b35e9f7a2776385a7",
    "engine/python/itl_workspace.py": "06e390dafc4933a211dadd2dd1284bf10a99e9460437663eb0ce06700573c388",
    "engine/python/test_catalog.py": "b5fd0ede072a2be3cb738646f75d9ab93cdded110f6ba6f7ca87876767fadeea"
  },
  "id": "worktree-questions",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "The offline ITL catalog lists inert declarations, traces a recorded input and compares ordered measurements over pinned Java and Pelican inventories. A reader can try a local copy, inspect a scoped diff and replay an answer with separately supplied evidence. The catalog never invokes project code or the live factory.",
  "title": "Discover and replay questions in one worktree catalog"
}
```
