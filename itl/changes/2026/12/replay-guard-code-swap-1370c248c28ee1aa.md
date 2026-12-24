# Limit memory wherever replay code is changed

Saving cases and using a change directly bypassed the limit on deliberate mutations. Install the data limit at the code swap, keep stricter limits and restore both code and limit on every exit. Test a single finite request so the test stays bounded if the protection regresses.

- [README.md](../../../../lib/README.md)
- [replay.py](../../../../lib/tools/replay.py)
- [test_replay.py](../../../../lib/tools/test_replay.py)

```json
{
  "evidence": {
    "lib/README.md": "8c0e2dfb37a66d7317218921bd1bac3f35a20ac3be0956b38349925e7768379b",
    "lib/tools/replay.py": "a506110351ca54c24aa93bc30fe5da16d15afec9c3ebcf02d4f6eeb7000203f8",
    "lib/tools/test_replay.py": "13e2e9f089e78a2b068fa064716ca98f394fd0771e10def9b5e0385c0f767a6e"
  },
  "id": "replay-guard-code-swap",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "Saving cases and using a change directly bypassed the limit on deliberate mutations. Install the data limit at the code swap, keep stricter limits and restore both code and limit on every exit. Test a single finite request so the test stays bounded if the protection regresses.",
  "title": "Limit memory wherever replay code is changed"
}
```
