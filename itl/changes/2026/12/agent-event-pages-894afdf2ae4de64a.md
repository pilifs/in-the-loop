# Include queued agent events in live event pages

A filtered Python read uses event pages and could miss every hook call waiting in the queue. The first live page now catches up like the unfiltered view. An offline read or one pinned to a head still leaves the queue alone.

- [events.rs](../../../../engine/cli/src/events.rs)
- [report.rs](../../../../engine/cli/src/report.rs)
- [agents.rs](../../../../engine/cli/tests/agents.rs)
- [events.md](../../../../engine/python/events.md)

```json
{
  "evidence": {
    "engine/cli/src/events.rs": "f6c45c590b8845b04d90c40dc0168962c6e9da49ca699a17fda916395e44de3b",
    "engine/cli/src/report.rs": "f3d17ffaa76147e08cf81bd7e224887f286a876f9ffd2c81a986e8c8568bd268",
    "engine/cli/tests/agents.rs": "d17bb74990360ce9d0b1e1ce73e382b003230f6a199069b4ece0842de69cc7cc",
    "engine/python/events.md": "7ea496deb20e27e72570ff723d4dabfd632160345d4df32d538c038cd0c13506"
  },
  "id": "agent-event-pages",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "A filtered Python read uses event pages and could miss every hook call waiting in the queue. The first live page now catches up like the unfiltered view. An offline read or one pinned to a head still leaves the queue alone.",
  "title": "Include queued agent events in live event pages"
}
```
