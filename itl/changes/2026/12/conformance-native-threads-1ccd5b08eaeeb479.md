# Run native conformance proofs on four threads

Each proof keeps its position in the corpus so the JVM checks and failure messages keep their original order. On the same revision of the checker, all 855 answers and both lists of JVM inputs matched byte for byte. A deliberately wrong expectation identified the monitor case.

- [conformance.rs](../../../../lib/tests/conformance.rs)

```json
{
  "evidence": {
    "lib/tests/conformance.rs": "493c2f4772494b08f646b18e6fcd978b93252f4b02353240bf30354038bce98e"
  },
  "id": "conformance-native-threads",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "Each proof keeps its position in the corpus so the JVM checks and failure messages keep their original order. On the same revision of the checker, all 855 answers and both lists of JVM inputs matched byte for byte. A deliberately wrong expectation identified the monitor case.",
  "title": "Run native conformance proofs on four threads"
}
```
