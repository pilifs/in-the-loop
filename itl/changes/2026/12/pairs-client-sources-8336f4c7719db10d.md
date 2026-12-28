# Require the shared procedure in Antigravity source checks

Antigravity now reports the shared procedure and operating notes by digest. The managed preflight stops when a required source is absent. A local source check cannot establish what a conversation loaded.

- [agent_client.py](../../../../factory/clients/agent_client.py)
- [agy_client.py](../../../../factory/clients/agy_client.py)
- [pairs-adoption-results.md](../../../../llm-dlc/loops/pairs-adoption-results.md)
- [esc-4fff77ff516b4b49ac58d979228c8077.json](../../../../llm-dlc/regressions/esc-4fff77ff516b4b49ac58d979228c8077.json)
- [test_agent_client.py](../../../../llm-dlc/tools/test_agent_client.py)
- [Previous change](../../2026/12/pairs-client-sources-6c71f9a42e37f1d9.md)

```json
{
  "brief": "pairs-adoption",
  "evidence": {
    "factory/clients/agent_client.py": "21e57c7166fd7cb12c5fd3f10e8fb9034b17da37d1da5b63e05ac120a9ccce86",
    "factory/clients/agy_client.py": "47a47d28c7d3b6bf5ab97a03cbf781f0b9430b2d3a9cad46c36be700516699a5",
    "llm-dlc/loops/pairs-adoption-results.md": "29bd4cf0b838ce4afa9aeef5a411e184f56ba81b4b1a00495798419d15e462d8",
    "llm-dlc/regressions/esc-4fff77ff516b4b49ac58d979228c8077.json": "586010a9f2c454c17d1dc736c8b88cdc4ff12be95b782b338b1420298035e6f2",
    "llm-dlc/tools/test_agent_client.py": "b64c86350ba277374b642dd56eedd5eb16324bde198138953fca663a74bcc570"
  },
  "id": "pairs-client-sources",
  "kind": "capability",
  "previous": "itl/changes/2026/12/pairs-client-sources-6c71f9a42e37f1d9.md",
  "schema": "itl-change/v1",
  "scope": "Antigravity now reports the shared procedure and operating notes by digest. The managed preflight stops when a required source is absent. A local source check cannot establish what a conversation loaded.",
  "title": "Require the shared procedure in Antigravity source checks"
}
```
