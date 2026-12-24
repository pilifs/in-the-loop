# Keep the shared journal like the history of a checkout

itl work writes one file with confirmed ends, as the second format of a checkout's history does, and one storage core keeps both. Requests that wait at the same time share their syncs. itl work upgrade moves the journal of an older itl, itl work pack compresses the older part, and itl work apply --stream takes many requests. New lookup tables are made without a lock, so nobody waits for them. The daily backup copies shared journals without keeping their lock.

- [ends.rs](../../../../engine/local/src/ends.rs)
- [past.rs](../../../../engine/local/src/past.rs)
- [work.rs](../../../../engine/local/src/work.rs)
- [older.rs](../../../../engine/local/src/work/older.rs)
- [tests.rs](../../../../engine/local/src/work/tests.rs)
- [crowd.py](../../../../engine/tools/crowd.py)
- [power_cut.py](../../../../engine/tools/power_cut.py)
- [backup.py](../../../../factory/services/backup.py)

```json
{
  "evidence": {
    "engine/local/src/ends.rs": "592568002f9ce4cb11dcfc1dd49c588abfa6e7c71aa4cc7df48631c6fba4a6c6",
    "engine/local/src/past.rs": "7e5d2aea27fd2c107dbef06157cea0df155f24ef0b96f1717ee8678711fa22c9",
    "engine/local/src/work.rs": "1f6080e31b0ba6cf946541c05791c34ec35dd974b43d96277cd69461146e1d2d",
    "engine/local/src/work/older.rs": "ba5eead8fd40f5c416f838fa7193d49c63aa65d14ccca813da706c192b2b1cce",
    "engine/local/src/work/tests.rs": "f7e8c8b875d8efdaffd7cabac78d106228ed4144ee47bbfd39ab09fb4c8d525c",
    "engine/tools/crowd.py": "1c34b6e9714a9199c5dc60ca576f63cd10161fefa8cd4755540d482da0d65f5c",
    "engine/tools/power_cut.py": "4beb6d760eb78aa33f3faa9f76f3c403aae3a89f7d58f662680c32b6c8427142",
    "factory/services/backup.py": "880b16065d1cd4f02825df7b2c5b7ff196fd4b3f55b245fc5b226940732a5113"
  },
  "id": "itl-shared-journal-storage",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "itl work writes one file with confirmed ends, as the second format of a checkout's history does, and one storage core keeps both. Requests that wait at the same time share their syncs. itl work upgrade moves the journal of an older itl, itl work pack compresses the older part, and itl work apply --stream takes many requests. New lookup tables are made without a lock, so nobody waits for them. The daily backup copies shared journals without keeping their lock.",
  "title": "Keep the shared journal like the history of a checkout"
}
```
