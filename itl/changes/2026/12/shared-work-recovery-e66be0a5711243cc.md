# Check the work journal before replacing its row log

A rebuild checks the last intact row log entry before discarding that log. Missing row folders and incomplete tips trigger recovery, and cleanup removes generated names only in the folders that create them. A normal open decodes the tip once.

- [work.rs](../../../../engine/local/src/work.rs)
- [tests.rs](../../../../engine/local/src/work/tests.rs)
- [Previous change](../../2026/12/shared-work-recovery-edfa74f9d0fb35d2.md)

```json
{
  "evidence": {
    "engine/local/src/work.rs": "c3b7fb0ea852d3ca09839dc4ea0d5d5e5e1c141f247f718ca9d18d4cdf41f63d",
    "engine/local/src/work/tests.rs": "98b4d0485d6a0f7809a780d42ff5995deea6eba580b6400e9c761137c18c0da7"
  },
  "id": "shared-work-recovery",
  "kind": "correction",
  "previous": "itl/changes/2026/12/shared-work-recovery-edfa74f9d0fb35d2.md",
  "schema": "itl-change/v1",
  "scope": "A rebuild checks the last intact row log entry before discarding that log. Missing row folders and incomplete tips trigger recovery, and cleanup removes generated names only in the folders that create them. A normal open decodes the tip once.",
  "title": "Check the work journal before replacing its row log"
}
```
