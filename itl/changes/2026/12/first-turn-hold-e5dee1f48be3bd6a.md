# Hold a session whose first turn lost its host

If the host of a Codex or Antigravity turn is killed before the client names its conversation, no second client starts. The session is held until reconcile binds the conversation or frees the session. A feature loop killed in that moment stops at its next start and says so.

- [README.md](../../../../factory/clients/README.md)
- [agent_client.py](../../../../factory/clients/agent_client.py)
- [esc-f8b1e6b78ea04a8384a470a42ee2d3e3.json](../../../../llm-dlc/regressions/esc-f8b1e6b78ea04a8384a470a42ee2d3e3.json)

```json
{
  "evidence": {
    "factory/clients/README.md": "2c6bbb11d8caf32254bae9b4ed14c9935ef05196da0b9dc9dddf624d78dc51f3",
    "factory/clients/agent_client.py": "10116550f41377a59f7fde080917a51e4f38fb032ee8c129bdc2ffc7aee67b37",
    "llm-dlc/regressions/esc-f8b1e6b78ea04a8384a470a42ee2d3e3.json": "6ea7dc91a54a5f49a7cfb98cd6f33f10b877657b2b004c72b4dc36b6c4fdf780"
  },
  "id": "first-turn-hold",
  "kind": "regression",
  "schema": "itl-change/v1",
  "scope": "If the host of a Codex or Antigravity turn is killed before the client names its conversation, no second client starts. The session is held until reconcile binds the conversation or frees the session. A feature loop killed in that moment stops at its next start and says so.",
  "title": "Hold a session whose first turn lost its host"
}
```
