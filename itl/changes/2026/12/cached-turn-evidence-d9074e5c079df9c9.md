# Check turn charges against separate fresh and cached counts

Allow a null event and optional null cache counters when the client evidence permits it. Check Codex fresh input, hits, writes and output separately. Check agy fresh input, reads and output under its separate accounting convention. Leave missing counts with unexplained cache use unpriced and retain full validation of the preceding log.

- [agent_client.py](../../../../llm-dlc/tools/agent_client.py)
- [test_agent_client.py](../../../../llm-dlc/tools/test_agent_client.py)

```json
{
  "evidence": {
    "llm-dlc/tools/agent_client.py": "2bb9ef835cbf5923d74046c4385e583beea9e1a1ae14c2ed6d0bb4ae7ce7a4e9",
    "llm-dlc/tools/test_agent_client.py": "2298ba6145c2f048603fc58601e03d51eca5fa9e6bfb476b0fc895b0a685190a"
  },
  "id": "cached-turn-evidence",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "Allow a null event and optional null cache counters when the client evidence permits it. Check Codex fresh input, hits, writes and output separately. Check agy fresh input, reads and output under its separate accounting convention. Leave missing counts with unexplained cache use unpriced and retain full validation of the preceding log.",
  "title": "Check turn charges against separate fresh and cached counts"
}
```
