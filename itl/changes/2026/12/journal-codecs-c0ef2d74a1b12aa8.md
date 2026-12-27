# Run journal encoding and recovery checks with just the Rust journal

The three codec checks keep their names and assertions in a journal-only integration target. Raw JSON values are enabled for tests.

- [Cargo.toml](../../../../engine/Cargo.toml)
- [journal_codecs.rs](../../../../engine/tests/journal_codecs.rs)
- [journal-codecs-results.md](../../../../llm-dlc/loops/journal-codecs-results.md)

```json
{
  "evidence": {
    "engine/Cargo.toml": "e434cba302bcdef05daae68577b9573c117ed4473db5ce51b5cfb324119ef110",
    "engine/tests/journal_codecs.rs": "bda8f7ad629ff1380aa1a1d798d1109ce278b82c0282782adae74139bad84256",
    "llm-dlc/loops/journal-codecs-results.md": "f5a8de1e29fad9025bc2caae2c06bd80c54f5b3af25407e8e300415a167aa0a7"
  },
  "id": "journal-codecs",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "The three codec checks keep their names and assertions in a journal-only integration target. Raw JSON values are enabled for tests.",
  "title": "Run journal encoding and recovery checks with just the Rust journal"
}
```
