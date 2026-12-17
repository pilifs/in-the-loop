# Check sparse event selections and append consistency

The Rust index checks ordered membership, labels left hidden and earlier cuts. A journal example compares a retry query against the full history.

- [ARCHITECTURE.md](../../../../ARCHITECTURE.md)
- [README.md](../../../../engine/README.md)
- [evidence.rs](../../../../engine/examples/evidence.rs)
- [evidence.rs](../../../../engine/src/evidence.rs)
- [digest.rs](../../../../lib/src/digest.rs)
- [event_engine.rs](../../../../lib/tests/event_engine.rs)

```json
{
  "brief": "getintheloop-north-star-2",
  "evidence": {
    "ARCHITECTURE.md": "7980ba1471bca475c703f9375d874ad95fdbd9e098bedf2ef15c8363f92dfa21",
    "engine/README.md": "761cd643fc5df90750739f58448f6e3e26ebd4345a29d235e582e709c6cb1d14",
    "engine/examples/evidence.rs": "dbea82697be625b781fd280a2e6bc926267fffe4cb41fc9b3411478837d645ab",
    "engine/src/evidence.rs": "eef3cea4f387b01b15fdef1fc78f9a8316d2fc945cc498f04ecff8846a5d8d61",
    "lib/src/digest.rs": "9519ca1e2919405513cafdebf30de4e074224726e6e9514263042a59428496e9",
    "lib/tests/event_engine.rs": "25113adec41e252dfe76452df5b13ed17b41ce3c6282a543acb5b92a9b8be8fd"
  },
  "id": "engine-evidence",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "The Rust index checks ordered membership, labels left hidden and earlier cuts. A journal example compares a retry query against the full history.",
  "title": "Check sparse event selections and append consistency"
}
```
