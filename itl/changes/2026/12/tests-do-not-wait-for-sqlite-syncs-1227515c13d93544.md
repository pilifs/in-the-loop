# A test fixture stops waiting for SQLite's syncs as well as its own: lib/tools/unsynced.py

lib/tools/unsynced.py gives a test fixture one call that replaces os.fsync and keeps every SQLite connection the test's process opens at synchronous=OFF, for the length of the test. Sandbox, Case and World call it, and three queue test files in setUpModule. test_promotion.py takes 41 s where it took 96, six files 103 s where they took 192, with the same tests passing. No product file changes. A child the test starts syncs as before.

- [test_unsynced.py](../../../../lib/tools/test_unsynced.py)
- [unsynced.py](../../../../lib/tools/unsynced.py)
- [events-review-refactor-results.md](../../../../llm-dlc/loops/events-review-refactor-results.md)
- [operating-notes.md](../../../../llm-dlc/operating-notes.md)
- [test_artifacts.py](../../../../llm-dlc/tools/test_artifacts.py)
- [test_brief_batch.py](../../../../llm-dlc/tools/test_brief_batch.py)
- [test_brief_queue.py](../../../../llm-dlc/tools/test_brief_queue.py)
- [test_checkpoint.py](../../../../llm-dlc/tools/test_checkpoint.py)
- [test_queue_kinds.py](../../../../llm-dlc/tools/test_queue_kinds.py)
- [test_wave_operations.py](../../../../llm-dlc/tools/test_wave_operations.py)

```json
{
  "evidence": {
    "lib/tools/test_unsynced.py": "8049e6a29854b7512245f0e5abc96ec2c73b117cee7e8109931d7ceffb4b773e",
    "lib/tools/unsynced.py": "e4df96c4c528ceddfbae7c7ed62e5d571cae32172f899a324933d638616aec50",
    "llm-dlc/loops/events-review-refactor-results.md": "0b71715a24be135131cbe463a5a43af62e289db90c11f6448413d339865bb5b7",
    "llm-dlc/operating-notes.md": "2a75bf42a2ac154013c26c818d65fb853d892a6744f5a3f679b950bbe21e8aab",
    "llm-dlc/tools/test_artifacts.py": "7d9d4040f9c304a0a2763e2b5fa6a1c1899c51d9af59f04c7431989657fc7700",
    "llm-dlc/tools/test_brief_batch.py": "6cc5ad2c4246f7685845d6f0d4f317d113c94dae474480cbc8cd22b33a2ef72b",
    "llm-dlc/tools/test_brief_queue.py": "ca7d443f987d8e37c5af3e7349f8f2f54da5df7a68267f37b96903174aaa3c33",
    "llm-dlc/tools/test_checkpoint.py": "ab123da531f22c7fc11adad48b029a10228963647fe4e523a0514d173c01ba42",
    "llm-dlc/tools/test_queue_kinds.py": "c9587b273d62425ff3bf5d42ae2d831b26d0394ad0cd8775383a0c54159aa46f",
    "llm-dlc/tools/test_wave_operations.py": "2029050759169b9a7182d325203ab4e3150d324ee90b9625456a2ecd878d9de5"
  },
  "id": "tests-do-not-wait-for-sqlite-syncs",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "lib/tools/unsynced.py gives a test fixture one call that replaces os.fsync and keeps every SQLite connection the test's process opens at synchronous=OFF, for the length of the test. Sandbox, Case and World call it, and three queue test files in setUpModule. test_promotion.py takes 41 s where it took 96, six files 103 s where they took 192, with the same tests passing. No product file changes. A child the test starts syncs as before.",
  "title": "A test fixture stops waiting for SQLite's syncs as well as its own: lib/tools/unsynced.py"
}
```
