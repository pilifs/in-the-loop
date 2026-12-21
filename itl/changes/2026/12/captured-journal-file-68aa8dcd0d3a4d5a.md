# Pin snapshot reads to an open journal and its physical end

Give a captured journal one owner for the clean head, private file and original length. Read each prefix positionally and report an unexpected EOF if a captured byte is missing. Use that same boundary for the existing snapshot export.

- [lib.rs](../../../../engine/local/src/lib.rs)
- [snapshot.rs](../../../../engine/local/src/snapshot.rs)

```json
{
  "evidence": {
    "engine/local/src/lib.rs": "9e8a7758110d87f868d2ac12b2652f183fc39b3bfd3cf2d2bf516c727ab8226c",
    "engine/local/src/snapshot.rs": "926fbe471c1a01fab66bf68046fd13935f97e2e4f41ee4f5708f4d1f5d1f6eb2"
  },
  "id": "captured-journal-file",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "Give a captured journal one owner for the clean head, private file and original length. Read each prefix positionally and report an unexpected EOF if a captured byte is missing. Use that same boundary for the existing snapshot export.",
  "title": "Pin snapshot reads to an open journal and its physical end"
}
```
