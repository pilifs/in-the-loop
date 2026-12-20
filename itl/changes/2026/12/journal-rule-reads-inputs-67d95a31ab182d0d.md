# Let a journal's rule read its own inputs, under the journal's unchanged check

A journal verification decoded every input line with the general JSON decoder and encoded it again through a writer the encoder could not inline. Rule::read_input (default: none) now lets a rule read its inputs by position; the journal takes them only when the general encoder gives the bytes on record, and otherwise decodes as before. Archive reads its records so. Verification takes 31 to 35% less and journal-reading commands 18 to 34% less; 96,106 runs on changed journals and 1,589 on valid ones print the same as before.

- [README.md](../../../../engine/README.md)
- [journal.rs](../../../../engine/src/journal.rs)
- [lib.rs](../../../../engine/src/lib.rs)
- [lib.rs](../../../../engine/standard/src/lib.rs)
- [model.rs](../../../../engine/standard/src/model.rs)
- [observations.rs](../../../../engine/standard/tests/observations.rs)
- [event_engine.rs](../../../../engine/tests/event_engine.rs)
- [events-review-refactor-results.md](../../../../llm-dlc/loops/events-review-refactor-results.md)

```json
{
  "evidence": {
    "engine/README.md": "2efce7736d30d25101b402fccedd13200f6be556b255cab1225cb6c04198434f",
    "engine/src/journal.rs": "c4f433d6737c5c94734bf06fb9730dcbc07da5435941037bf6d857cbbb1644ac",
    "engine/src/lib.rs": "7206115d8d6ab60a519190c8d85415c7ba7588f6366a48eb970fcca9cd4fb60c",
    "engine/standard/src/lib.rs": "08237264b95b26dd436997e78061faeeb6f3876cf8621e66772c324925078929",
    "engine/standard/src/model.rs": "f78903a5902595ba6ed5a22c2a5afc5b5e4aafc56dc4355bc3f62a961d9ef8a1",
    "engine/standard/tests/observations.rs": "3a14202aa6458f327b2dd60db7d52cc64e16f5a67c4e387713ea4004fc665738",
    "engine/tests/event_engine.rs": "d06beac9a8cb7d9dccb4fcd3d88b6341bcc2217a35da5055cdb9ee173af054b0",
    "llm-dlc/loops/events-review-refactor-results.md": "38a5ffda566a26fd0c696db10f6dc4d01a0ce5fdb9ae9a15e796154d71d5a4cf"
  },
  "id": "journal-rule-reads-inputs",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "A journal verification decoded every input line with the general JSON decoder and encoded it again through a writer the encoder could not inline. Rule::read_input (default: none) now lets a rule read its inputs by position; the journal takes them only when the general encoder gives the bytes on record, and otherwise decodes as before. Archive reads its records so. Verification takes 31 to 35% less and journal-reading commands 18 to 34% less; 96,106 runs on changed journals and 1,589 on valid ones print the same as before.",
  "title": "Let a journal's rule read its own inputs, under the journal's unchanged check"
}
```
