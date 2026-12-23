# Require a successful agy command before tracing a plain commit

A failed command could print a success message and trigger the commit hook, as could a command that agy stopped. The fallback and the recorder now use the same status header. Both stop reading there so long output costs no list of lines. An unfamiliar non-tool step leaves observation running.

- [agy_client.py](../../../../llm-dlc/tools/agy_client.py)
- [client_events.py](../../../../llm-dlc/tools/client_events.py)
- [test_agy.py](../../../../llm-dlc/tools/test_agy.py)
- [component.py](../../../../replays/turns/component.py)

```json
{
  "evidence": {
    "llm-dlc/tools/agy_client.py": "d0c38f08c14ce6d618f463b20dd901172d450891f0ff904fe476bc887223336f",
    "llm-dlc/tools/client_events.py": "1920bbd49cae271cc19531addceab8c1b2de4090dc08f8d9eabed8fc15ad4e89",
    "llm-dlc/tools/test_agy.py": "f0a66af58708c5c5e04b4dcb6ce5f201f0c27696c9c1303c29b729b643533182",
    "replays/turns/component.py": "1d7a8f4e34ae2f2e341610b46ff355927c7d1cce51a2f7eb83d54e9a61861dd9"
  },
  "id": "agy-commit-fallback",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "A failed command could print a success message and trigger the commit hook, as could a command that agy stopped. The fallback and the recorder now use the same status header. Both stop reading there so long output costs no list of lines. An unfamiliar non-tool step leaves observation running.",
  "title": "Require a successful agy command before tracing a plain commit"
}
```
