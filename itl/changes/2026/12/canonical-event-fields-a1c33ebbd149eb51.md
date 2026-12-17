# Check canonical event bytes while selecting intact fields

The Rust engine checks complete JSON commitments and lends exact input spans for up to 64 object paths. It rejects invalid unselected siblings and limits nesting to 128 containers.

- [ARCHITECTURE.md](../../../../ARCHITECTURE.md)
- [README.md](../../../../engine/README.md)
- [canonical.rs](../../../../engine/examples/canonical.rs)
- [canonical.rs](../../../../engine/src/canonical.rs)
- [lib.rs](../../../../engine/src/lib.rs)
- [event_engine.rs](../../../../lib/tests/event_engine.rs)
- [getintheloop-north-star-2-results.md](../../../../llm-dlc/loops/getintheloop-north-star-2-results.md)

```json
{
  "brief": "getintheloop-north-star-2",
  "evidence": {
    "ARCHITECTURE.md": "f9c73f64ec61d3b3ca2c18a15da32473d4bab7a6fc635227b43e9803f4267160",
    "engine/README.md": "1c6c2f7169b2d08392ccd1efde6ffc22e185b58fd94bac20f2079f6c7f20a7f2",
    "engine/examples/canonical.rs": "9b8f89ea6cfa96fa280cfdb2c6e9986ae94dea4cb5b754b999420097239b56a7",
    "engine/src/canonical.rs": "be07b955d885819c0e42cbd331d90ac4ea409539e81c3d6699ba23dabd73e0c1",
    "engine/src/lib.rs": "28d436cf32261a53c19be7be8a8cc7954b6a9782b68b265c328119ce180544f2",
    "lib/tests/event_engine.rs": "651e108737b6fd9642c2873fc4983b1bff883358461ec2868e9666f2c112b6a3",
    "llm-dlc/loops/getintheloop-north-star-2-results.md": "36f35589a5f2875e8bf0647b00e5a0212d444ffcc08a78248a4e3cc7affe2007"
  },
  "id": "canonical-event-fields",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "The Rust engine checks complete JSON commitments and lends exact input spans for up to 64 object paths. It rejects invalid unselected siblings and limits nesting to 128 containers.",
  "title": "Check canonical event bytes while selecting intact fields"
}
```
