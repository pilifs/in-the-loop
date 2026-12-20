# Keep recording during session and event reports

Release the shared directory lock before rendering a verified report. The reader checks attachments against the original index and buffers the result while the next command can record its start.

- [report.rs](../../../../engine/cli/src/report.rs)
- [README.md](../../../../engine/local/README.md)

```json
{
  "brief": "getintheloop-events-north-star",
  "evidence": {
    "engine/cli/src/report.rs": "90a22fa0e6ac77bd6dac7c85c0fc8bb2b2ec8eb8fae9bc44ee5b6c06cf873be0",
    "engine/local/README.md": "1efd5968b7f38fef5e1b4ae2d78717e53cd9fed0d1c875429fe0d7901a174137"
  },
  "id": "itl-render-unlocked",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "Release the shared directory lock before rendering a verified report. The reader checks attachments against the original index and buffers the result while the next command can record its start.",
  "title": "Keep recording during session and event reports"
}
```
