# Let the watcher resolve routine ad hoc merges

The watcher can keep a private two-parent merge through interruptions and line advances while the producer continues. Admission still checks ownership and trace custody.

- [writer.py](../../../../llm-dlc/tools/sync_commands/writer.py)
- [test_writer_merges.py](../../../../llm-dlc/tools/test_writer_merges.py)
- [writer_commit.py](../../../../llm-dlc/tools/writer_commit.py)
- [writer_workspace.py](../../../../llm-dlc/tools/writer_workspace.py)

```json
{
  "evidence": {
    "llm-dlc/tools/sync_commands/writer.py": "b3d787590904cd223088457001da2037365b0a6b128a7900d2e838f0c75b03b2",
    "llm-dlc/tools/test_writer_merges.py": "d5ec37fd1885a01ca4540b60423caa663c1b0d64e33537f380ba1765a6f88fef",
    "llm-dlc/tools/writer_commit.py": "203207a76ff64924e41f4e3f8cfc5401c0307bcbe83fbc8e492839e8f8859a5f",
    "llm-dlc/tools/writer_workspace.py": "418b844de42941bf1c1fb73921c59e8fae1ac30d1ff851ef21cbe7355360ce18"
  },
  "id": "watcher-merge-resolution",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "The watcher can keep a private two-parent merge through interruptions and line advances while the producer continues. Admission still checks ownership and trace custody.",
  "title": "Let the watcher resolve routine ad hoc merges"
}
```
