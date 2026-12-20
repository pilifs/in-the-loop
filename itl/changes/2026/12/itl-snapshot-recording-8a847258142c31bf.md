# Continue recording while a private snapshot is saved

The source lock now covers only the choice of journal head and byte length. A slow copy can finish alongside new sessions while preserving the earlier head and its verified attachments.

- [README.md](../../../../engine/local/README.md)
- [payload.rs](../../../../engine/local/src/payload.rs)
- [snapshot.rs](../../../../engine/local/src/snapshot.rs)

```json
{
  "brief": "getintheloop-events-north-star",
  "evidence": {
    "engine/local/README.md": "ae2873db8b2c2611a037e3ecc669db72cc3a9875d8c1d0935d854583a01ecb28",
    "engine/local/src/payload.rs": "8514696586d977f6c066e79d1a0ee98a7376163fe5d2116fb3c9e315aadf4922",
    "engine/local/src/snapshot.rs": "7bf1d1faa8ceb6d80cd074100c9776f174c9c1f259b3c77dbdd1b47ba5f39afe"
  },
  "id": "itl-snapshot-recording",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "The source lock now covers only the choice of journal head and byte length. A slow copy can finish alongside new sessions while preserving the earlier head and its verified attachments.",
  "title": "Continue recording while a private snapshot is saved"
}
```
