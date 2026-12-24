# A checkout's itl history can keep all payloads in one file, so a write waits for two short syncs

itl history upgrade changes one worktree's history to a second format and downgrade changes it back. Nothing changes by itself. Older versions of itl refuse an upgraded history. The daily backup copies both formats up to what was confirmed.

- [README.md](../../../../engine/local/README.md)
- [ends.rs](../../../../engine/local/src/ends.rs)
- [tests.rs](../../../../engine/local/src/ends/tests.rs)
- [switch.rs](../../../../engine/local/src/switch.rs)
- [backup.py](../../../../factory/services/backup.py)
- [test_backup.py](../../../../factory/test_backup.py)

```json
{
  "evidence": {
    "engine/local/README.md": "aae97d194dc56fa836e22bd4b3474dffd2da0a298864f9df3bf5d32b93300ca8",
    "engine/local/src/ends.rs": "edd43b0cedeb521ac99cb82608b2035b469381745f9bc5907827a0430d83ba09",
    "engine/local/src/ends/tests.rs": "ba401e54935e5115bd8dd2c02c7d5e40176102e04652ea3f5f9eb8442e2d2088",
    "engine/local/src/switch.rs": "a66c6f5953c2404d2fb70103b96d8460298ff391be891ca05c653987bc959797",
    "factory/services/backup.py": "1fd83f9c675d351b64194b6505f3fbb39b574766cbe5faef66fe236be44c05f3",
    "factory/test_backup.py": "4251e46e574e6c6bad45dcf00ca50bfc5d0dbfac5ea7040b9d75382b58fd7759"
  },
  "id": "itl-history-second-format",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "itl history upgrade changes one worktree's history to a second format and downgrade changes it back. Nothing changes by itself. Older versions of itl refuse an upgraded history. The daily backup copies both formats up to what was confirmed.",
  "title": "A checkout's itl history can keep all payloads in one file, so a write waits for two short syncs"
}
```
