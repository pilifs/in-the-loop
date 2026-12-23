# Rebuild older work indexes before checking for an actor

Format 3 rebuilds rows that may lack the actor index before a lookup or conditional write. Claims can group by actor and renew all the work taken earlier in the same request. Failed checks preserve exact names, and large choice lists no longer compare every pair of words.

- [work.rs](../../../../engine/local/src/work.rs)
- [tests.rs](../../../../engine/local/src/work/tests.rs)
- [facts.rs](../../../../engine/work/src/facts.rs)
- [rules.rs](../../../../engine/work/src/rules.rs)
- [rules.rs](../../../../engine/work/tests/rules.rs)

```json
{
  "evidence": {
    "engine/local/src/work.rs": "8ffdd82b9239a7d4b78ec79ce7c92e32abdba5aeb63f80312822456186b94968",
    "engine/local/src/work/tests.rs": "f168664e0f34be930a9b80e4b1fb55ba9339fee2c94d2de06e6ebaab86365cc8",
    "engine/work/src/facts.rs": "7c5f66b91bda113cc9cda64b155ed762845ae60562b47c2442890237294a3141",
    "engine/work/src/rules.rs": "ee726f33959fd27e1c192408df2c34ee99da53e00b244cae35300dba54121bbc",
    "engine/work/tests/rules.rs": "e91cb2025b04580d9ad2a40f1b3daac183f1f904fff68ea3ea0a4270d9aec93e"
  },
  "id": "shared-work-actor-index",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "Format 3 rebuilds rows that may lack the actor index before a lookup or conditional write. Claims can group by actor and renew all the work taken earlier in the same request. Failed checks preserve exact names, and large choice lists no longer compare every pair of words.",
  "title": "Rebuild older work indexes before checking for an actor"
}
```
