# Check the committed launch before recording application events

The Python client returned by Events.launched checks the start group on every append. A second worktree can reuse the same invocation ID without acquiring the first launch’s events or triggering its subscriptions.

- [events.rs](../../../../engine/cli/src/events.rs)
- [adoption.rs](../../../../engine/cli/tests/adoption.rs)
- [itl_events.py](../../../../engine/python/itl_events.py)

```json
{
  "brief": "getintheloop-events-north-star",
  "evidence": {
    "engine/cli/src/events.rs": "b28f07cd753b33e67179c8fec7f69c6138619a74f97345603dea4273612f53a9",
    "engine/cli/tests/adoption.rs": "cafb7471e6f98a579eb505550918265ad77b1ec3721739bc6c6bf4ff1eb2ba71",
    "engine/python/itl_events.py": "b23e2855ab1ffc463a1066b2f064fb3f62ef2210acd1d42e956f9c864b0d86f4"
  },
  "id": "events-check-launch-revision",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "The Python client returned by Events.launched checks the start group on every append. A second worktree can reuse the same invocation ID without acquiring the first launch’s events or triggering its subscriptions.",
  "title": "Check the committed launch before recording application events"
}
```
