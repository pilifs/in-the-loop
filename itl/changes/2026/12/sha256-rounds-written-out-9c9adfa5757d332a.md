# Hash a journal a third faster: all 64 SHA-256 rounds written out

engine/src/digest/sha256.rs: the compression function writes all 64 rounds out, reads a block's words in the rounds that use them, takes the block as an array of 64 bytes and computes the choice with one AND; incremental.rs takes whole blocks the same way. Same digests (published values, every frame of four journals, 23 commands byte for byte). 600 MB/s where it was 440 to 460; a verification takes 18 to 19% less and journal-reading commands 4 to 10% less. The page also records a measured proposal: eight frames hashed at once in lanes, for a build with AVX2.

- [incremental.rs](../../../../engine/src/digest/incremental.rs)
- [sha256.rs](../../../../engine/src/digest/sha256.rs)
- [events-review-refactor-results.md](../../../../llm-dlc/loops/events-review-refactor-results.md)

```json
{
  "evidence": {
    "engine/src/digest/incremental.rs": "e3b15d0036a61052bfad1c5aab84be2dca95e10fa6897c069ac8230b833e8284",
    "engine/src/digest/sha256.rs": "a9b725f98d8dc02eb974b5fd9fce09bbf96e44dd226e457ecddd238c75e0e16d",
    "llm-dlc/loops/events-review-refactor-results.md": "cee96ef925d6f8520ed0bde5a27df31e466f82580ddd09880343ca33a9c7cf20"
  },
  "id": "sha256-rounds-written-out",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "engine/src/digest/sha256.rs: the compression function writes all 64 rounds out, reads a block's words in the rounds that use them, takes the block as an array of 64 bytes and computes the choice with one AND; incremental.rs takes whole blocks the same way. Same digests (published values, every frame of four journals, 23 commands byte for byte). 600 MB/s where it was 440 to 460; a verification takes 18 to 19% less and journal-reading commands 4 to 10% less. The page also records a measured proposal: eight frames hashed at once in lanes, for a build with AVX2.",
  "title": "Hash a journal a third faster: all 64 SHA-256 rounds written out"
}
```
