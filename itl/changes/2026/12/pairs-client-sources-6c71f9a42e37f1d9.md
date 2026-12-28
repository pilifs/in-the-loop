# Separate Claude instruction sources from Codex prompt checks

An instruction check for Claude reports checkout sources and never launches the Codex renderer. It leaves actual session loading open for the operator.

- [agent_client.py](../../../../factory/clients/agent_client.py)
- [test_agent_client.py](../../../../llm-dlc/tools/test_agent_client.py)

```json
{
  "brief": "pairs-adoption",
  "evidence": {
    "factory/clients/agent_client.py": "2b356f5d65758094ce943373560a96ea77e5d38795755497c9fa8aaf994f65d6",
    "llm-dlc/tools/test_agent_client.py": "6431450974893e1adebc04b5fc95ff763bfe20d2076581b073f6caf022ee1357"
  },
  "id": "pairs-client-sources",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "An instruction check for Claude reports checkout sources and never launches the Codex renderer. It leaves actual session loading open for the operator.",
  "title": "Separate Claude instruction sources from Codex prompt checks"
}
```
