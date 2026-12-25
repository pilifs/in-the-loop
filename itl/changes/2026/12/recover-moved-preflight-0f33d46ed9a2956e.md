# Recover an unissued first attempt on either side of the store move

The session lock and the exact original intent prove that a first prompt could not have been authorized. Restore a moved store to provisional status before removing the public intent, so a second interruption can be recovered with the same checks. Missing or copied markers and stale siblings remain insufficient.

- [managed_worker.py](../../../../factory/clients/managed_worker.py)
- [test_managed_worker.py](../../../../llm-dlc/tools/test_managed_worker.py)

```json
{
  "evidence": {
    "factory/clients/managed_worker.py": "4e3f11e955a3523dbd7b3a9fd8e42023857d1b51478a70b5a8d48d927e06d64b",
    "llm-dlc/tools/test_managed_worker.py": "f486bf4780d61bd200754347448a94abbb0d1a3e5c5342462666840edb7829c6"
  },
  "id": "recover-moved-preflight",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "The session lock and the exact original intent prove that a first prompt could not have been authorized. Restore a moved store to provisional status before removing the public intent, so a second interruption can be recovered with the same checks. Missing or copied markers and stale siblings remain insufficient.",
  "title": "Recover an unissued first attempt on either side of the store move"
}
```
