# Keep other agent statuses readable when one payload is missing

The last event for a session or a client depends on its own payload. A missing payload now affects only its row. The journal must still verify for every row in its worktree. Claude Code, Codex and agy share that verification when they report on the same worktree.

- [agents.rs](../../../../engine/cli/src/agents.rs)
- [hooks.rs](../../../../engine/cli/src/events/hooks.rs)
- [agents.rs](../../../../engine/cli/tests/agents.rs)
- [Previous change](../../2026/12/agent-hook-status-53c0a0762d4d563a.md)

```json
{
  "evidence": {
    "engine/cli/src/agents.rs": "3dec40c5f1a103409af84e33287e7c94bf0b3777a9b0ad14c3d536ddcbdabf4f",
    "engine/cli/src/events/hooks.rs": "4c0143c9678cfda4c70b9cec6c8321a2f580e16a3b39b63b37fbf6f54a2cd7f7",
    "engine/cli/tests/agents.rs": "871a2c528db08a308cdf95832ffcfd3e0eca11ecadd5ee43cc4cf8c9911d662f"
  },
  "id": "agent-hook-status",
  "kind": "correction",
  "previous": "itl/changes/2026/12/agent-hook-status-53c0a0762d4d563a.md",
  "schema": "itl-change/v1",
  "scope": "The last event for a session or a client depends on its own payload. A missing payload now affects only its row. The journal must still verify for every row in its worktree. Claude Code, Codex and agy share that verification when they report on the same worktree.",
  "title": "Keep other agent statuses readable when one payload is missing"
}
```
