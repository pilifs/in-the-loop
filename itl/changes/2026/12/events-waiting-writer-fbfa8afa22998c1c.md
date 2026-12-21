# Let a waiting journal writer pause incoming readers

The private local store keeps concurrent reads while allowing an append to acquire the directory between them. Readers do not initialize storage, and offline copies need no new files.

- [README.md](../../../../engine/local/README.md)
- [lib.rs](../../../../engine/local/src/lib.rs)

```json
{
  "brief": "getintheloop-events-north-star",
  "evidence": {
    "engine/local/README.md": "31212eb69e64e4ad7705122ef498a6dc2e81534eb2e2fe7b7990f59f2909f734",
    "engine/local/src/lib.rs": "6c6d7e4391f1944afcc6cd4863ed0a916e83206e4ce8e614cb26e93265919b75"
  },
  "id": "events-waiting-writer",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "The private local store keeps concurrent reads while allowing an append to acquire the directory between them. Readers do not initialize storage, and offline copies need no new files.",
  "title": "Let a waiting journal writer pause incoming readers"
}
```
