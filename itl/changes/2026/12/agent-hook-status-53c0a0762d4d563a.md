# Show the last hook event for each running conversation

A prior event could make the status claim that every session was recorded even after the hooks were disabled. Show the start and latest report side by side for each worktree, flag a report that predates this launch, and distinguish missing events from unreadable evidence. Report the user setting that disables hooks without changing it. Open only the latest payload of each running session.

- [README.md](../../../../engine/cli/README.md)
- [agents.rs](../../../../engine/cli/src/agents.rs)
- [settings.rs](../../../../engine/cli/src/agents/settings.rs)
- [hooks.rs](../../../../engine/cli/src/events/hooks.rs)
- [agents.rs](../../../../engine/cli/tests/agents.rs)

```json
{
  "evidence": {
    "engine/cli/README.md": "1f3d54df94a1ffa6f34c4075f370b2b003227880ea38319efd177e8c83c10b64",
    "engine/cli/src/agents.rs": "6db3e29bea99d5b04fb3f75a7f45c69d7a70cf8e73f2aa93481df4bc9ba4b16f",
    "engine/cli/src/agents/settings.rs": "8572c02c96584e287fe42f4618c969c06e86588ee64629f0f0e4ded750ba3ac7",
    "engine/cli/src/events/hooks.rs": "cac72f381744ca9504463da558fdc07ac5dc199dde9fc134852f499336d46775",
    "engine/cli/tests/agents.rs": "f82cd24a3c7df2b8c43bf144e9463b824eeb835b0db505340660e8e1162222f6"
  },
  "id": "agent-hook-status",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "A prior event could make the status claim that every session was recorded even after the hooks were disabled. Show the start and latest report side by side for each worktree, flag a report that predates this launch, and distinguish missing events from unreadable evidence. Report the user setting that disables hooks without changing it. Open only the latest payload of each running session.",
  "title": "Show the last hook event for each running conversation"
}
```
