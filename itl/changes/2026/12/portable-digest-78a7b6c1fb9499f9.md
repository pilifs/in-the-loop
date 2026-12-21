# Reduce overhead in the existing portable journal digest

Use the reviewed portable SHA-256 implementation in the existing engine and its incremental reader. Preserve the algorithm, on-disk format, supported processors and single-threaded behavior.

- [incremental.rs](../../../../engine/src/digest/incremental.rs)
- [sha256.rs](../../../../engine/src/digest/sha256.rs)

```json
{
  "evidence": {
    "engine/src/digest/incremental.rs": "26ba3a0bd376f3ec6529b2a82b3613ca1cc52417e04f2a8c6744e80781a6d65f",
    "engine/src/digest/sha256.rs": "a9b725f98d8dc02eb974b5fd9fce09bbf96e44dd226e457ecddd238c75e0e16d"
  },
  "id": "portable-digest",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "Use the reviewed portable SHA-256 implementation in the existing engine and its incremental reader. Preserve the algorithm, on-disk format, supported processors and single-threaded behavior.",
  "title": "Reduce overhead in the existing portable journal digest"
}
```
