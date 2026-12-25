# Stop event appends at the first oversized line

When a line over 8 MiB arrived with its newline, itl events append --stream could reply with an error and still write later batches. It now returns exit 3 at that line regardless of read boundaries. Earlier batches keep their replies. A line of exactly 8 MiB is still accepted.

- [lines.rs](../../../../engine/cli/src/lines.rs)
- [streams.rs](../../../../engine/cli/tests/streams.rs)
- [events.md](../../../../engine/python/events.md)

```json
{
  "evidence": {
    "engine/cli/src/lines.rs": "ffb9ba0d033a8d1783d4cf15964eb23028319c777f443f1e49ab7d2337baab8b",
    "engine/cli/tests/streams.rs": "3707643951706440fe67a4fef5699de60dea4b2aa5b90001a4334c0a5341aea3",
    "engine/python/events.md": "9bbe26d3d39e8d59fabd87961927d9b1b311b25b017a1237d8eb59e2ba95ac9d"
  },
  "id": "event-stream-line-limit",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "When a line over 8 MiB arrived with its newline, itl events append --stream could reply with an error and still write later batches. It now returns exit 3 at that line regardless of read boundaries. Earlier batches keep their replies. A line of exactly 8 MiB is still accepted.",
  "title": "Stop event appends at the first oversized line"
}
```
