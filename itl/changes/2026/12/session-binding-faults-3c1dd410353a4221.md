# Stop turns on a damaged binding and after a killed host

A Codex or Antigravity session whose binding file is damaged no longer starts a new conversation, and the feature loop stops before its first turn. After a killed host the next turn waits until the old client has ended, then goes on and names the missed end.

- [README.md](../../../../factory/clients/README.md)
- [agent_client.py](../../../../factory/clients/agent_client.py)
- [esc-8fb31e026f804e918f05b18816822b1a.json](../../../../llm-dlc/regressions/esc-8fb31e026f804e918f05b18816822b1a.json)
- [esc-950f3a695cb74196a88dea4d1cf83875.json](../../../../llm-dlc/regressions/esc-950f3a695cb74196a88dea4d1cf83875.json)

```json
{
  "evidence": {
    "factory/clients/README.md": "dbca534ba82b57fa2f82aeddaef267cd86de0baf358e383164540216c3eef515",
    "factory/clients/agent_client.py": "90ebadeb60ea1bab8eca2a0f8f29fbebcea91d56a6036861496ddd8eba3e883e",
    "llm-dlc/regressions/esc-8fb31e026f804e918f05b18816822b1a.json": "bdf6a3be1ca0f30efc269036e2791816425553655b99b57d532afa01b2358f37",
    "llm-dlc/regressions/esc-950f3a695cb74196a88dea4d1cf83875.json": "6836f3356cb8d63f878852fa6d631b72a2518338ef1fa00704adf952d33dee6e"
  },
  "id": "session-binding-faults",
  "kind": "regression",
  "schema": "itl-change/v1",
  "scope": "A Codex or Antigravity session whose binding file is damaged no longer starts a new conversation, and the feature loop stops before its first turn. After a killed host the next turn waits until the old client has ended, then goes on and names the missed end.",
  "title": "Stop turns on a damaged binding and after a killed host"
}
```
