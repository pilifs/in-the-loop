# Find possible contributors from the file in a commit

Compare a committed file with recorded outputs from steps on the commit's parents. Review each match and choose which steps to link. A dirty checkout, later work and withdrawn assertions stay separate.

- [git.rs](../../../../engine/adapters/src/git.rs)
- [sessions.rs](../../../../engine/cli/src/sessions.rs)
- [adoption.rs](../../../../engine/cli/tests/adoption.rs)

```json
{
  "brief": "getintheloop-events-north-star",
  "evidence": {
    "engine/adapters/src/git.rs": "d4861dff16c79d6b6733eb714ab86172f48b4f5cb9000208b25a6e492ca245c3",
    "engine/cli/src/sessions.rs": "504c5a3a1b9d5aaf03ff2feb148a547150fb096eac400fe51c10e7e8a7cd2090",
    "engine/cli/tests/adoption.rs": "67417ad74d982b84a3bab2c924c51306bcd41d21b1aca257bc3c5f60218209a4"
  },
  "id": "committed-output-lookup",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "Compare a committed file with recorded outputs from steps on the commit's parents. Review each match and choose which steps to link. A dirty checkout, later work and withdrawn assertions stay separate.",
  "title": "Find possible contributors from the file in a commit"
}
```
