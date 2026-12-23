# Withhold unconfirmed journal entries from read-only readers

In the failed sync simulation a reader with read-only access reported events that disappeared after the cut. A later sync alone can miss the original error. Require a rewrite for an unconfirmed tail. An intact log line matching the final head still proves earlier writes even if an earlier line is gone.

- [work.rs](../../../../engine/local/src/work.rs)
- [tests.rs](../../../../engine/local/src/work/tests.rs)
- [segments.rs](../../../../engine/src/journal/segments.rs)
- [event_engine.rs](../../../../engine/tests/event_engine.rs)
- [README.md](../../../../engine/work/README.md)

```json
{
  "evidence": {
    "engine/local/src/work.rs": "59f499614b27b5a084070bf2981942968b7621a34c7512ddc26720e2659f460c",
    "engine/local/src/work/tests.rs": "0d4daae353e4a2400a6559ef2202425294856d7211d561a4d1e1c703c34058d2",
    "engine/src/journal/segments.rs": "c788064c9d32e564cc68f01108f9af073ca9271589273b6d537f341d4fa4ffc5",
    "engine/tests/event_engine.rs": "3da5f8d1d1cd170427807e2cc08105eb600841f6419354759ba9c4b374f6c7e1",
    "engine/work/README.md": "caa5cb68095d3547750369a50ea239ef168e52cb34d061ecdc3f58802ffabe11"
  },
  "id": "shared-work-read-only-sync",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "In the failed sync simulation a reader with read-only access reported events that disappeared after the cut. A later sync alone can miss the original error. Require a rewrite for an unconfirmed tail. An intact log line matching the final head still proves earlier writes even if an earlier line is gone.",
  "title": "Withhold unconfirmed journal entries from read-only readers"
}
```
