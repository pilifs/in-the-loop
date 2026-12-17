# Reconcile a revised inbox review against a durable local destination

Separate the review audit ID from the intended flag record. Compare exact payloads across revisions, bind identity before the first write and fence prior writers inside destination transactions. This exercise uses only a private local database.

- [recovery.md](../../../../llm-dlc/tools/loop_review/recovery.md)
- [shadow_inbox.py](../../../../llm-dlc/tools/loop_review/shadow_inbox.py)
- [test_shadow_inbox.py](../../../../llm-dlc/tools/test_shadow_inbox.py)

```json
{
  "brief": "getintheloop-causal-graph-north-star",
  "evidence": {
    "llm-dlc/tools/loop_review/recovery.md": "5389b94daaa147eb72223bdc95e31694b27483d827bb9d2123ddfa6dff317e92",
    "llm-dlc/tools/loop_review/shadow_inbox.py": "06458fc4bcb5d35fd30b297086c949e3414fffa2a306029671dbdf1a4850cb45",
    "llm-dlc/tools/test_shadow_inbox.py": "b812b66c8e907185a644ced6cc99fb3f2e4b61aed8cf2186212646cf86d6e493"
  },
  "id": "shadow-action-identity",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "Separate the review audit ID from the intended flag record. Compare exact payloads across revisions, bind identity before the first write and fence prior writers inside destination transactions. This exercise uses only a private local database.",
  "title": "Reconcile a revised inbox review against a durable local destination"
}
```
