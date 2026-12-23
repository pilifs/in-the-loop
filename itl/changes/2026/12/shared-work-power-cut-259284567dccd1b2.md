# Keep a new shared journal through a power cut

Creating or restoring a shared journal synced everything in its folder but not the folders above it. After a power cut a file system could have lost the whole journal, although it was confirmed. These folders are synced now before the repository names the journal. A simulation from recorded writes and syncs found this, and nothing else that was confirmed got lost in it.

- [repository.rs](../../../../engine/local/src/work/repository.rs)
- [README.md](../../../../engine/work/README.md)

```json
{
  "evidence": {
    "engine/local/src/work/repository.rs": "4dc737f1b35d6093126928f6dba6cddb58809fae7c70ac81bc166738043c5bee",
    "engine/work/README.md": "32f49c46477fb8de4f207b82efa5964f71207886fc39d772735044e5d6b0bddf"
  },
  "id": "shared-work-power-cut",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "Creating or restoring a shared journal synced everything in its folder but not the folders above it. After a power cut a file system could have lost the whole journal, although it was confirmed. These folders are synced now before the repository names the journal. A simulation from recorded writes and syncs found this, and nothing else that was confirmed got lost in it.",
  "title": "Keep a new shared journal through a power cut"
}
```
