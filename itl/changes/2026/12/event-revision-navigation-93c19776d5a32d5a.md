# Keep sessions, commit links and events at one journal revision

Reopen a turn at a recorded stage and follow its inputs and outcomes without later corrections changing the historical view. The read-only projection verifies the full journal and selects complete groups before loading their payloads. Factory reports now read a selected revision in one call.

- [events.rs](../../../../engine/cli/src/events.rs)
- [main.rs](../../../../engine/cli/src/main.rs)
- [report.rs](../../../../engine/cli/src/report.rs)
- [adoption.rs](../../../../engine/cli/tests/adoption.rs)
- [lib.rs](../../../../engine/local/src/lib.rs)
- [itl_events.py](../../../../engine/python/itl_events.py)
- [journal.rs](../../../../engine/src/journal.rs)
- [event_demo.py](../../../../llm-dlc/tools/event_demo.py)
- [factory_events.py](../../../../llm-dlc/tools/factory_events.py)

```json
{
  "brief": "getintheloop-events-north-star",
  "evidence": {
    "engine/cli/src/events.rs": "359702b412aab10d57f16de13acfddad13c236cf87c169b2a1b8b74e1f62f959",
    "engine/cli/src/main.rs": "b7accc04a56683f5e8d6071d763f49dae6569de5e632589966ccc573625dbd41",
    "engine/cli/src/report.rs": "9bb84b63897f5fb8695c5237e8205b335ec3a538e972731b5fc027d63643747d",
    "engine/cli/tests/adoption.rs": "04752df7fc10faef5ff3d00e70ee4f80a5c3bc4ef57985ded69d479f6bb026f6",
    "engine/local/src/lib.rs": "119cdb58e8e77efe0c3c2803e1a2b704128d2d009d919adfae9356a2e2286071",
    "engine/python/itl_events.py": "6f88e8c798a42b16575cd3f1b555a6d72a61b2f90fb83940e0c2203efdb87346",
    "engine/src/journal.rs": "be101202b53bc84fb3ee7358338af7febe6f43a5616ce12be1ed36f330f46140",
    "llm-dlc/tools/event_demo.py": "7f83aac0daca15d61a391896fd0a71f041a5f599d43d74b47dbbafaf00c0e394",
    "llm-dlc/tools/factory_events.py": "7f1a3533670156219985a0d1a4aac02ec717434a782994ed7faf73f64fa08de7"
  },
  "id": "event-revision-navigation",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "Reopen a turn at a recorded stage and follow its inputs and outcomes without later corrections changing the historical view. The read-only projection verifies the full journal and selects complete groups before loading their payloads. Factory reports now read a selected revision in one call.",
  "title": "Keep sessions, commit links and events at one journal revision"
}
```
