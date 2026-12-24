# Wait for the disk once per itl write, and import far faster

In the second format, a write syncs its content together with the slot of the write before and does not wait for its own. One of the two slots is always on the disk and leads to everything confirmed. Tables of rows have a filter for new keys, so the rows moved to rows-2. A stream reads ahead, and other threads decode, check that groups read back the same and make new tables. One history took 101,000 events of 1.4 KB per second for a minute.

- [lines.rs](../../../../engine/cli/src/lines.rs)
- [streams.rs](../../../../engine/cli/tests/streams.rs)
- [ends.rs](../../../../engine/local/src/ends.rs)
- [past.rs](../../../../engine/local/src/past.rs)
- [table.rs](../../../../engine/local/src/rows/table.rs)
- [waiting.rs](../../../../engine/local/src/waiting.rs)
- [lib.rs](../../../../engine/sha/src/lib.rs)
- [tail.rs](../../../../engine/src/journal/tail.rs)
- [power_cut.py](../../../../engine/tools/power_cut.py)

```json
{
  "evidence": {
    "engine/cli/src/lines.rs": "57751ecdf0f98c5d0b3245d68c74a1541bba1d7e18287522b6afc4c9a0e55df7",
    "engine/cli/tests/streams.rs": "1809f345e11714a4f68ec857e18a8a0f93e593dfd53111590f42471855fa4585",
    "engine/local/src/ends.rs": "17d64a111d2938d4652e01a7e9d9c612fc7703a56fffa9dedc24d1aef3a657a2",
    "engine/local/src/past.rs": "4fcd2fa21c6bcdc8e024b8d2e640147df9d517852e94c7bc1ffecb8497404bed",
    "engine/local/src/rows/table.rs": "af450b17816b513be22511e1222737274376490aaf5c84aaf4ee2f431a02f879",
    "engine/local/src/waiting.rs": "712493ed39b1fd1e019f6a1a00c2af2fe1f4faf7b2a85badb5f43b6fa4d41b37",
    "engine/sha/src/lib.rs": "d8f2746426f7969df97e1a8992ddcee76b523c9b93df5a0e0cb7a3f792b37990",
    "engine/src/journal/tail.rs": "388451df81f1a1f21b4190a0de65be0afaa0bc974cd5ad5b35d45f53032905a3",
    "engine/tools/power_cut.py": "20e4b5e644359aa500e8ecfcce44a57d6904f6053d4857ed84a5cb44c0a69fe2"
  },
  "id": "itl-write-once",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "In the second format, a write syncs its content together with the slot of the write before and does not wait for its own. One of the two slots is always on the disk and leads to everything confirmed. Tables of rows have a filter for new keys, so the rows moved to rows-2. A stream reads ahead, and other threads decode, check that groups read back the same and make new tables. One history took 101,000 events of 1.4 KB per second for a minute.",
  "title": "Wait for the disk once per itl write, and import far faster"
}
```
