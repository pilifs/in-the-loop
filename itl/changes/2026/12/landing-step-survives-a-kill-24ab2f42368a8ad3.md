# Keep Git refusals distinct from interrupted landings

A refused update leaves other processes’ locks and pre-existing refs alone. Retries settle an interrupted step before reading the receipt. Recovery checks the saved instructions and the original ref conditions before it finishes a partial update.

- [specification.md](../../../../llm-dlc/specification.md)
- [commit_writer.py](../../../../llm-dlc/tools/commit_writer.py)
- [writer.py](../../../../llm-dlc/tools/sync_commands/writer.py)
- [test_writer_recovery.py](../../../../llm-dlc/tools/test_writer_recovery.py)
- [Previous change](../../2026/12/landing-step-survives-a-kill-c31a308a50ef379b.md)

```json
{
  "evidence": {
    "llm-dlc/specification.md": "13af56710d346f91b8d08f521f7ca5e8c149091544fbda04f44b07fda066325e",
    "llm-dlc/tools/commit_writer.py": "b832b2c660ae00dbdb5c420cebc9094400b768c462696da387bf4919c8c8668b",
    "llm-dlc/tools/sync_commands/writer.py": "defd03fa9b71cef8d76696a05d6be2eb38ebdcaa4da327c529c7c9c0ae4fa474",
    "llm-dlc/tools/test_writer_recovery.py": "5b879bc93dd41a7d189efa168e1174290483f582e815127481bec679fd2b1785"
  },
  "id": "landing-step-survives-a-kill",
  "kind": "correction",
  "previous": "itl/changes/2026/12/landing-step-survives-a-kill-c31a308a50ef379b.md",
  "schema": "itl-change/v1",
  "scope": "A refused update leaves other processes’ locks and pre-existing refs alone. Retries settle an interrupted step before reading the receipt. Recovery checks the saved instructions and the original ref conditions before it finishes a partial update.",
  "title": "Keep Git refusals distinct from interrupted landings"
}
```
