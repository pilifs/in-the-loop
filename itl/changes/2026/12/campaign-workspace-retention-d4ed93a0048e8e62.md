# Keep recovery copies outside retained directories in rehearsal

The enrolled cleanup guard now checks whether the recovery target itself or a directory containing the entry is a retained workspace. A recorded copy attempt on the first version became a refusal before copying. An ordinary destination still received the verified bytes.

- [campaigns.md](../../../../factory/campaigns.md)
- [prune_workspaces.py](../../../../factory/landing/prune_workspaces.py)
- [esc-73c29cd76c24447c95c4a6bb705bd437.json](../../../../llm-dlc/regressions/esc-73c29cd76c24447c95c4a6bb705bd437.json)
- [test_prune_workspaces.py](../../../../llm-dlc/tools/test_prune_workspaces.py)
- [Previous change](../../2026/12/campaign-workspace-retention-fbfbf24ebde8a20f.md)

```json
{
  "evidence": {
    "factory/campaigns.md": "a413831f59916dbd6925665c34c0496a19dfac4d68ecff9705405cd19854677e",
    "factory/landing/prune_workspaces.py": "05c1bc127296bdb5da803333de8b3094fb18a4871046a15fb516d19afdc2e5b8",
    "llm-dlc/regressions/esc-73c29cd76c24447c95c4a6bb705bd437.json": "a597c8c3453964b837d4296dba132924c6e1308e80ff887009f10817c5a4b665",
    "llm-dlc/tools/test_prune_workspaces.py": "5d7c03f332e4693a0b38947e367d35172a1477391636046744296f5c44c089e5"
  },
  "id": "campaign-workspace-retention",
  "kind": "correction",
  "previous": "itl/changes/2026/12/campaign-workspace-retention-fbfbf24ebde8a20f.md",
  "schema": "itl-change/v1",
  "scope": "The enrolled cleanup guard now checks whether the recovery target itself or a directory containing the entry is a retained workspace. A recorded copy attempt on the first version became a refusal before copying. An ordinary destination still received the verified bytes.",
  "title": "Keep recovery copies outside retained directories in rehearsal"
}
```
