# Copy the commit ledger without dropping its locks

Copying the ledger inside the maintenance service could destroy it. A separate process makes the copy now. The damage of 21 and 22 December probably came from this.

- [test_commit_writer.py](../../../../llm-dlc/tools/test_commit_writer.py)
- [writer_ledger.py](../../../../llm-dlc/tools/writer_ledger.py)
- [findings.md](../../../../verification/findings.md)

```json
{
  "evidence": {
    "llm-dlc/tools/test_commit_writer.py": "21177ee4f002cbbdc1dda705fa088eb0ee9ab5c5cd01cb357bbdc0c7f817b772",
    "llm-dlc/tools/writer_ledger.py": "6ea821266efaaa8d3d979fe84a44a5d419e9c479664808a7e25b67024e2fde3e",
    "verification/findings.md": "2eec97a81a8f7aed1e8cf806eb28e7ef69dceaadf6c83d83463da8286f5e7068"
  },
  "id": "ledger-copy-drops-locks",
  "kind": "regression",
  "schema": "itl-change/v1",
  "scope": "Copying the ledger inside the maintenance service could destroy it. A separate process makes the copy now. The damage of 21 and 22 December probably came from this.",
  "title": "Copy the commit ledger without dropping its locks"
}
```
