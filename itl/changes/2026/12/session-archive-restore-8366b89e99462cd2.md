# Check compressed restore writes through the gzip trailer

In the disabled archive rehearsal, a compressed restore now requires the destination to accept every gzip byte. Missing or short counts fail immediately. An interrupted copy leaves the caller's stream open for disposal and propagates the original error.

- [session_archive.py](../../../../factory/services/session_archive.py)
- [session-archive.md](../../../../factory/session-archive.md)
- [test_session_archive.py](../../../../factory/test_session_archive.py)

```json
{
  "evidence": {
    "factory/services/session_archive.py": "fc109d7870a0d416ad5e30eb30a47101de15840cbdf6188ed8f19a336f08e86a",
    "factory/session-archive.md": "5c2fa5b196b215bade8fa632e00e8e91ce6545512b892a3984d47ecbcf8b4fec",
    "factory/test_session_archive.py": "dc2c90b7e8948893a855d6595755db2018123bcfdee610375871f0ef5a026fdb"
  },
  "id": "session-archive-restore",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "In the disabled archive rehearsal, a compressed restore now requires the destination to accept every gzip byte. Missing or short counts fail immediately. An interrupted copy leaves the caller's stream open for disposal and propagates the original error.",
  "title": "Check compressed restore writes through the gzip trailer"
}
```
