# Check every journal row before persistence

Reject raw line breaks in rules, decisions, effects and touched states before persistence. The storage benchmark retained its v1 digest across 100,000 inputs.

- [README.md](../../../../engine/README.md)
- [lib.rs](../../../../engine/bridge/src/lib.rs)
- [journal.rs](../../../../engine/src/journal.rs)

```json
{
  "brief": "getintheloop-north-star-2",
  "evidence": {
    "engine/README.md": "a531cfd7e528eac099d87ba9f70abefc86e9cc0ff6c7f530ee460fb2adc98d40",
    "engine/bridge/src/lib.rs": "595025abd7da3a846a5c415bc57658dc435e910b0b6190284696597e5933a6fa",
    "engine/src/journal.rs": "adfa7353818ff7ef6519c2a0914345da0cb9911cc1eda756328bec0f73817508"
  },
  "id": "journal-frame-boundaries",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "Reject raw line breaks in rules, decisions, effects and touched states before persistence. The storage benchmark retained its v1 digest across 100,000 inputs.",
  "title": "Check every journal row before persistence"
}
```
