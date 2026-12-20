# Follow application events from a recorded invocation

A foreground command can pass its recorded start to a cooperating child. Session and event views follow declared references in either direction on a worktree or a private snapshot.

- [capture.rs](../../../../engine/cli/src/capture.rs)
- [events.rs](../../../../engine/cli/src/events.rs)
- [sessions.rs](../../../../engine/cli/src/sessions.rs)
- [adoption.rs](../../../../engine/cli/tests/adoption.rs)
- [itl_events.py](../../../../engine/python/itl_events.py)

```json
{
  "brief": "getintheloop-events-north-star",
  "evidence": {
    "engine/cli/src/capture.rs": "1aa03b106f6d48649ece0a8287a55f25aa22ca7ebed5ba376d50a06a3fd0b382",
    "engine/cli/src/events.rs": "cbc80edff214e4447a515c5175dc0db65cbf9a3b394055fe34e6024a1b472603",
    "engine/cli/src/sessions.rs": "b38d6ca5a3fbab8311eef7b21494b5f24bb0ae4dd68b06e08c207e1902370683",
    "engine/cli/tests/adoption.rs": "b51033bf91c95fb24d7ecf15cf66c4e4e86f8a7ea267a2494f8e2269616dc8bc",
    "engine/python/itl_events.py": "e363aab4c6c4d831e57fc24bf40579e86f2134203370aee6f72a2fb39b70fed5"
  },
  "id": "session-application-events",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "A foreground command can pass its recorded start to a cooperating child. Session and event views follow declared references in either direction on a worktree or a private snapshot.",
  "title": "Follow application events from a recorded invocation"
}
```
