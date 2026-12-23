# Bound memory when matching late tool results

A batch of late results could keep every earlier payload decoded until the last lookup. Group the requested starts by payload, read each payload once and release it before moving on. Keep the session and launch checks for every match. In an isolated history with 8,000 tool starts and 40 delayed failures, the process used about 17,700 KiB at peak instead of 23,100 KiB.

- [hooks.rs](../../../../engine/cli/src/events/hooks.rs)
- [agents.rs](../../../../engine/cli/tests/agents.rs)

```json
{
  "evidence": {
    "engine/cli/src/events/hooks.rs": "a3546276cc2b7d51799fc26902bfd0117df6c1d140571c4bc0dcc2b5d390adc4",
    "engine/cli/tests/agents.rs": "14c5c5e15760f0cfc279b200ce04a783288f28f454a450166cb2e4778ef7bbc7"
  },
  "id": "agent-late-results",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "A batch of late results could keep every earlier payload decoded until the last lookup. Group the requested starts by payload, read each payload once and release it before moving on. Keep the session and launch checks for every match. In an isolated history with 8,000 tool starts and 40 delayed failures, the process used about 17,700 KiB at peak instead of 23,100 KiB.",
  "title": "Bound memory when matching late tool results"
}
```
