# Check rule-specific journal inputs against the canonical encoding

Allow a rule to read its inputs from a frame. Keep exact re-encoding as the acceptance check and use the general decoder on any mismatch, including an invalid consumed length. Add the standard Archive reader.

- [ARCHITECTURE.md](../../../../ARCHITECTURE.md)
- [README.md](../../../../engine/README.md)
- [journal.rs](../../../../engine/src/journal.rs)
- [lib.rs](../../../../engine/src/lib.rs)
- [lib.rs](../../../../engine/standard/src/lib.rs)
- [model.rs](../../../../engine/standard/src/model.rs)
- [observations.rs](../../../../engine/standard/tests/observations.rs)
- [event_engine.rs](../../../../engine/tests/event_engine.rs)

```json
{
  "evidence": {
    "ARCHITECTURE.md": "e3e536166108324ee786fdf700b60cb5b0acd4e6b9f74cacb7c595a03ac91656",
    "engine/README.md": "3b5aa9ab35bff6e1770217bfe22dd29c34ba56011976ec730ae79c9dbf635944",
    "engine/src/journal.rs": "27836c1258e6df9c71c41f39a8a7edb762fffc429da94fc8acd6d143ca0847be",
    "engine/src/lib.rs": "7206115d8d6ab60a519190c8d85415c7ba7588f6366a48eb970fcca9cd4fb60c",
    "engine/standard/src/lib.rs": "08237264b95b26dd436997e78061faeeb6f3876cf8621e66772c324925078929",
    "engine/standard/src/model.rs": "f78903a5902595ba6ed5a22c2a5afc5b5e4aafc56dc4355bc3f62a961d9ef8a1",
    "engine/standard/tests/observations.rs": "ed5778f3c7c8b2bd0134d8a13bae8cbe3644f849bf0ece29783fb1772436ee37",
    "engine/tests/event_engine.rs": "17fc6c07210be6abc2229219507e7b634ba03859373f22b9aa9c2594063139ca"
  },
  "id": "canonical-input-reader",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "Allow a rule to read its inputs from a frame. Keep exact re-encoding as the acceptance check and use the general decoder on any mismatch, including an invalid consumed length. Add the standard Archive reader.",
  "title": "Check rule-specific journal inputs against the canonical encoding"
}
```
