# Accept one earlier evidence digest in proof-03 history

The writer accepts the earlier page digest recorded by one frozen note in commit 4afa8eb0a445. The exception requires the full introducing commit, both paths and both SHA-256 digests. Every other evidence check still applies.

- [change_log.py](../../../../factory/landing/change_log.py)
- [test_change_log.py](../../../../llm-dlc/tools/test_change_log.py)

```json
{
  "evidence": {
    "factory/landing/change_log.py": "4720727c210ed0ad1abf305e642e74dabcb5f2f1bd5908c4f98139c288830dc2",
    "llm-dlc/tools/test_change_log.py": "50f6b5e1848489c06b4e7e5ca518dfea5fde22187c3a1a1a10ba70a00f16edf1"
  },
  "id": "proof-03-change-note",
  "kind": "decision",
  "schema": "itl-change/v1",
  "scope": "The writer accepts the earlier page digest recorded by one frozen note in commit 4afa8eb0a445. The exception requires the full introducing commit, both paths and both SHA-256 digests. Every other evidence check still applies.",
  "title": "Accept one earlier evidence digest in proof-03 history"
}
```
