# Let open readers follow payloads moved by packing

Readers opened before the first pack can still read their original payloads after pack --free removes the separate files. They find the moved bytes by digest and verify them without advancing the reader's head. This also works for detached readers.

- [README.md](../../../../engine/local/README.md)
- [tests.rs](../../../../engine/local/src/pack/tests.rs)
- [payload.rs](../../../../engine/local/src/payload.rs)
- [Previous change](../../2026/12/itl-packed-history-851de1c5a29abeee.md)

```json
{
  "evidence": {
    "engine/local/README.md": "ce54e792e0c25bfc3a940a77142f34c112d9b56281970fcbf2afaacbde042958",
    "engine/local/src/pack/tests.rs": "7303cc0f61a5e958ae445aa598b7f47ecadbdcc2942a1646520990eadf81d685",
    "engine/local/src/payload.rs": "371e0e070f7f0f823130efd2bf7674da266a0f4bab4906a8024c068803752609"
  },
  "id": "itl-packed-history",
  "kind": "correction",
  "previous": "itl/changes/2026/12/itl-packed-history-851de1c5a29abeee.md",
  "schema": "itl-change/v1",
  "scope": "Readers opened before the first pack can still read their original payloads after pack --free removes the separate files. They find the moved bytes by digest and verify them without advancing the reader's head. This also works for detached readers.",
  "title": "Let open readers follow payloads moved by packing"
}
```
