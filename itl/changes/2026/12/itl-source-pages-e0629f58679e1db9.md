# Filter a stream of event pages by source

Applications can select exact sources and literal prefixes without shifting journal cursors or skipping payload checks. The writer's automatic progress refresh and saved status now share one reader. Test cost history receives only requests, estimates and timing records from its own sources.

- [events.rs](../../../../engine/cli/src/events.rs)
- [adoption.rs](../../../../engine/cli/tests/adoption.rs)
- [events.md](../../../../engine/python/events.md)
- [itl_events.py](../../../../engine/python/itl_events.py)
- [test_costs.py](../../../../lib/tools/test_costs.py)
- [getintheloop-events-north-star-results.md](../../../../llm-dlc/loops/getintheloop-events-north-star-results.md)
- [writer_events.py](../../../../llm-dlc/tools/writer_events.py)

```json
{
  "brief": "getintheloop-events-north-star",
  "evidence": {
    "engine/cli/src/events.rs": "29ef4d65d496b37ccf8b9f161f81c5bef7e151ff9ea446c758913f7321f61b8b",
    "engine/cli/tests/adoption.rs": "07aaf9bdef445c7aa7cf1da0aa39489e7f593a136d6fcd38031b292b148c0104",
    "engine/python/events.md": "ea073e99f9060a24a179396b6cf1d6f8e5cc1fe03bda567e8c4ff2e0f2d3a8fa",
    "engine/python/itl_events.py": "109f733a5376d017bb76c9263689a7dafb21461a51f8447a1d3aa38231ce9c28",
    "lib/tools/test_costs.py": "738114eee11457f9e34b044736e5fcff40ba363c9bf29c796c4ff529644ecab3",
    "llm-dlc/loops/getintheloop-events-north-star-results.md": "9c5a2fb77dbcabcd52ab061c7f7d345d6dcad32db1c1f9b7dbc616681462c70a",
    "llm-dlc/tools/writer_events.py": "81fabfdd1b988ca3ce30ad0b035a530a500823cc5c96b963cabdeac041fb367b"
  },
  "id": "itl-source-pages",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "Applications can select exact sources and literal prefixes without shifting journal cursors or skipping payload checks. The writer's automatic progress refresh and saved status now share one reader. Test cost history receives only requests, estimates and timing records from its own sources.",
  "title": "Filter a stream of event pages by source"
}
```
