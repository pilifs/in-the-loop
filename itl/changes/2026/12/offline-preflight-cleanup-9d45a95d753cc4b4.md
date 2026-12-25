# Reclaim abandoned preflights and bound message rereads

A later offline launch checks the session lock, ownership marker and absence of a binding before reclaiming a provisional directory. The OpenCode reader stops requesting pages at the deadline and refuses a replaced or shortened message prefix.

- [managed_worker.py](../../../../factory/clients/managed_worker.py)
- [opencode_messages.py](../../../../factory/clients/opencode_messages.py)
- [trial_transport.py](../../../../factory/clients/trial_transport.py)
- [test_client_continuity.py](../../../../llm-dlc/tools/test_client_continuity.py)
- [test_managed_worker.py](../../../../llm-dlc/tools/test_managed_worker.py)

```json
{
  "evidence": {
    "factory/clients/managed_worker.py": "eaad8af5b38aa6caf078e5d621dd325a129467cdb79eca7355023d0760bd6c12",
    "factory/clients/opencode_messages.py": "9f6c1b3dd2b6cf76f1e5c66ec027bb1b490400c0ceb93143456e33c6d834c8ea",
    "factory/clients/trial_transport.py": "e9fbbf597a9623327271c537fbe3cb77d60034390e452c18ad36ba07adfe0dc4",
    "llm-dlc/tools/test_client_continuity.py": "8551abedf138d7ba85d06a7c289e4a9f63b16ea49ac6dcf2e50251c7074a7662",
    "llm-dlc/tools/test_managed_worker.py": "68737e4ba4fa24817afdc3828bbdc9d0b4d4bfe588afa229e622c899da4af13a"
  },
  "id": "offline-preflight-cleanup",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "A later offline launch checks the session lock, ownership marker and absence of a binding before reclaiming a provisional directory. The OpenCode reader stops requesting pages at the deadline and refuses a replaced or shortened message prefix.",
  "title": "Reclaim abandoned preflights and bound message rereads"
}
```
