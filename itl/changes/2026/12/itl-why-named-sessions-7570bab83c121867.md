# Let itl why show the session behind a commit

A commit leads to every recorded session whose ID is in its message, and to the turn in which it was made. A merge leads to the sessions of the commits it brings in. No link has to be made by hand.

- [README.md](../../../../engine/cli/README.md)
- [hooks.rs](../../../../engine/cli/src/events/hooks.rs)
- [named.rs](../../../../engine/cli/src/named.rs)
- [agents.rs](../../../../engine/cli/tests/agents.rs)

```json
{
  "evidence": {
    "engine/cli/README.md": "09986d840f55bf605142605ab3fd02bdeb92bc4f943c72c4aa3d8efe482ef21a",
    "engine/cli/src/events/hooks.rs": "2e9de7a9f4950cd4b89db73734c72d04c47cd38e50ee63e015906fec32ecee93",
    "engine/cli/src/named.rs": "004d804f2dbed31eec1dedfdb8acd35da59ed78741057ce388df90d8e3a4d3f7",
    "engine/cli/tests/agents.rs": "4c06aded91aea4c160a8709ecd6abc1679cff6eafbdc42197053e62626a51104"
  },
  "id": "itl-why-named-sessions",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "A commit leads to every recorded session whose ID is in its message, and to the turn in which it was made. A merge leads to the sessions of the commits it brings in. No link has to be made by hand.",
  "title": "Let itl why show the session behind a commit"
}
```
