# Keep existing project files out of setup and removal instructions

A project may already keep shared questions, examples and tests under .itl. Setup names its two files and the guide reference when describing what to commit. The install page separates uninstalling the binary from reversing setup and keeps existing source copies and unrelated project files out of the removal steps.

- [init.rs](../../../../engine/cli/src/init.rs)
- [adoption.rs](../../../../engine/cli/tests/adoption.rs)
- [install.md](../../../../engine/install.md)

```json
{
  "evidence": {
    "engine/cli/src/init.rs": "eea0177d8e24a492c23267228ac06aae4477ddbc82bf4b74e9eb28741c39fa8a",
    "engine/cli/tests/adoption.rs": "7aea5590cb04831b6c056be36e6f73d319eec7bf54175e5e01dd3cbd2090f6ad",
    "engine/install.md": "1bcd68aaed2004c9a6e6d30437de19cb81f9fa7d7f7ccb88be58cb0462181418"
  },
  "id": "itl-preserve-project-files",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "A project may already keep shared questions, examples and tests under .itl. Setup names its two files and the guide reference when describing what to commit. The install page separates uninstalling the binary from reversing setup and keeps existing source copies and unrelated project files out of the removal steps.",
  "title": "Keep existing project files out of setup and removal instructions"
}
```
