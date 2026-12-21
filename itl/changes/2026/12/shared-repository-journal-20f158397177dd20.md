# Share work between the checkouts of a repository

itl work keeps events, claimed work and commands in one journal for every checkout. Its rules match the writer's ledger on random requests and on a copy of the real ledger. Nothing uses it yet.

- [work.rs](../../../../engine/local/src/work.rs)
- [README.md](../../../../engine/work/README.md)
- [ledger_load.py](../../../../engine/work/ledger_load.py)
- [rules.rs](../../../../engine/work/src/rules.rs)
- [ledger.rs](../../../../engine/work/tests/ledger.rs)

```json
{
  "brief": "itl-work-journal",
  "evidence": {
    "engine/local/src/work.rs": "bfbdff196d25f8b8b601f0bf8c0261a8a12ffabfc711e6bd5dd05278b49b7195",
    "engine/work/README.md": "5fd564703c07b83d983d607a29e72044b3a9ed63f7ab9247f27718b074aa7ff4",
    "engine/work/ledger_load.py": "43506a60dd3de9d409d2254d0d66d6c42dce5e87f0e342b6c5406debeeaee890",
    "engine/work/src/rules.rs": "8d7565bf243644a77953db9eb802684eaef80a6cc76d5b34918c76f22b18f903",
    "engine/work/tests/ledger.rs": "44de43f9308fd4c8e669fd3b62679f85fa23e9a9692f236f047aeb747c2146f8"
  },
  "id": "shared-repository-journal",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "itl work keeps events, claimed work and commands in one journal for every checkout. Its rules match the writer's ledger on random requests and on a copy of the real ledger. Nothing uses it yet.",
  "title": "Share work between the checkouts of a repository"
}
```
