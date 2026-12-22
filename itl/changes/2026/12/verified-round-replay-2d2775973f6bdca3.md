# Use the checked source bytes when replaying merge rounds

Read historical observations, catalogs and provider records from the bytes that passed the digest check. Ignore an unlisted catalog and reject incomplete or noninteger wave allowances.

- [merge_discovery.py](../../../../llm-dlc/tools/merge_discovery.py)
- [merge_provider.py](../../../../llm-dlc/tools/merge_provider.py)
- [round_records.py](../../../../llm-dlc/tools/round_records.py)
- [test_merge_discovery.py](../../../../llm-dlc/tools/test_merge_discovery.py)
- [test_round_events.py](../../../../llm-dlc/tools/test_round_events.py)

```json
{
  "evidence": {
    "llm-dlc/tools/merge_discovery.py": "44cb20aaded2fd7abbcda1a2ce473d6d14482ffc56316c76392eb88f4e76bbc2",
    "llm-dlc/tools/merge_provider.py": "fdfe1e68159d5dfa09fa57303331dd4da3457ffaeaf92a3994e49704f4779a07",
    "llm-dlc/tools/round_records.py": "7f7933dd0d7ad577beaeafd2207627c593ceb619a5d499722aa6ce69e98e0c46",
    "llm-dlc/tools/test_merge_discovery.py": "121f76ad49fc27a3ff834ac2d5a7b393cbd9399ca153050ee185d2038890f751",
    "llm-dlc/tools/test_round_events.py": "93cf699c88dc2251fbc3a778d5fa930f74916c76217c5885b7b9803bcafede13"
  },
  "id": "verified-round-replay",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "Read historical observations, catalogs and provider records from the bytes that passed the digest check. Ignore an unlisted catalog and reject incomplete or noninteger wave allowances.",
  "title": "Use the checked source bytes when replaying merge rounds"
}
```
