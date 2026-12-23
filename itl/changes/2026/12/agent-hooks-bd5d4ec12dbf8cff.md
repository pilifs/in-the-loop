# Show when each running Claude Code session was last heard from

itl agents used to call a session recorded once any event of it had ever arrived. It now lists each running Claude Code session with its last event, counts those without one since their start, and names disableAllHooks as a reason. An older itl leaves the queue alone, because it would take a Codex or agy session for one of Claude Code. Setup no longer switches on agy commands that the user had switched off, and a project path that is not UTF-8 no longer stops it. Events that get lost still leave no mark.

- [agents.rs](../../../../engine/cli/src/agents.rs)
- [settings.rs](../../../../engine/cli/src/agents/settings.rs)
- [hooks.rs](../../../../engine/cli/src/events/hooks.rs)
- [agents.rs](../../../../engine/cli/tests/agents.rs)
- [Previous change](../../2026/12/agent-hooks-cfca33c4d0f62374.md)

```json
{
  "evidence": {
    "engine/cli/src/agents.rs": "bcb06275816c74570cdbab0c77a21845112cf4cc2457bf24e8360ec0d1c57ece",
    "engine/cli/src/agents/settings.rs": "4822d37d6dc65589b5e0ce86438da44d84073cece3361e1c0f0e55b7a767b608",
    "engine/cli/src/events/hooks.rs": "1ec6eb17a26247598dbfcb89421e03ed734656cf7209fbf1e1a0ac2fc45f253f",
    "engine/cli/tests/agents.rs": "760211b2a314c2fa6c03f068e2d3498c0fff03d63e0d652e1e95ef4807317433"
  },
  "id": "agent-hooks",
  "kind": "correction",
  "previous": "itl/changes/2026/12/agent-hooks-cfca33c4d0f62374.md",
  "schema": "itl-change/v1",
  "scope": "itl agents used to call a session recorded once any event of it had ever arrived. It now lists each running Claude Code session with its last event, counts those without one since their start, and names disableAllHooks as a reason. An older itl leaves the queue alone, because it would take a Codex or agy session for one of Claude Code. Setup no longer switches on agy commands that the user had switched off, and a project path that is not UTF-8 no longer stops it. Events that get lost still leave no mark.",
  "title": "Show when each running Claude Code session was last heard from"
}
```
