# Let versions of itl differ on one shared journal

An older itl keeps words it does not know for who acted, how that is known and where a kind of event comes from, and skips fields it does not know. It no longer needs an update at the same moment. A later one can make the rows of an older journal again and restore older backups. Only journals and backups of the trial versions are refused. Requests stay as strict as before, so nothing can be hidden in them.

- [work.rs](../../../../engine/local/src/work.rs)
- [copies.rs](../../../../engine/local/src/work/copies.rs)
- [tests.rs](../../../../engine/local/src/work/tests.rs)
- [facts.rs](../../../../engine/work/src/facts.rs)
- [model.rs](../../../../engine/work/src/model.rs)
- [request.rs](../../../../engine/work/src/request.rs)
- [rules.rs](../../../../engine/work/tests/rules.rs)

```json
{
  "evidence": {
    "engine/local/src/work.rs": "1d4f27edc91fe4fb27ce2c62779f1d088c0d500960aa016c88953e6ecd086a1f",
    "engine/local/src/work/copies.rs": "26ba6fe484b50e678b5091ca0a5c9ee182ed2c038f24f69871bf8d685795f125",
    "engine/local/src/work/tests.rs": "6890148f48d27a2c4f03199b1ed9fcdd53b7f9cd5b0feea3b2f6586ef92b2ef9",
    "engine/work/src/facts.rs": "00bd09be9714e8191cee8dc93295e66489d5e15a048ba274fcc9bde332031324",
    "engine/work/src/model.rs": "f0fcf4530895c5cadce6fb29ff899cba93f1bd7b7e19f2e773582018d7857c3e",
    "engine/work/src/request.rs": "e566d4a2f37d19231088dba64153ba556eaf20e8243fda660e8246f08d497b4d",
    "engine/work/tests/rules.rs": "482a2f6d9a3ba600bc498edb1fa669082d6f3fa89b147c41b0049a989ed6f472"
  },
  "id": "shared-work-versions",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "An older itl keeps words it does not know for who acted, how that is known and where a kind of event comes from, and skips fields it does not know. It no longer needs an update at the same moment. A later one can make the rows of an older journal again and restore older backups. Only journals and backups of the trial versions are refused. Requests stay as strict as before, so nothing can be hidden in them.",
  "title": "Let versions of itl differ on one shared journal"
}
```
