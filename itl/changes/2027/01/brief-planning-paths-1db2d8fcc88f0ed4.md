# Keep brief approvals pinned across a change of destination

Separate draft parsing and definition building from delivery. Read both accepted folders, preserve recorded attachment paths and reject competing edits. A disposable queue resumes an interrupted admission, amends the definition and retries without a second confirmation. The watched inbox stays in place.

- [brief_paths.py](../../../../factory/base/brief_paths.py)
- [brief_authoring.py](../../../../factory/briefs/brief_authoring.py)
- [brief_read.py](../../../../factory/briefs/brief_read.py)
- [test_brief_paths.py](../../../../factory/test_brief_paths.py)
- [test_brief_intake.py](../../../../llm-dlc/tools/test_brief_intake.py)
- [made-up-move.json](../../../../replays/brief-paths/made-up-move.json)

```json
{
  "evidence": {
    "factory/base/brief_paths.py": "7672df3fd6442d5a2b036924530a5e30d0dd88ef9235f7aa24c50924e9b63bcd",
    "factory/briefs/brief_authoring.py": "9f8e75f53d30c027e4ad9d16b7ddff3f9110075b2f3ac33807d290505d47229c",
    "factory/briefs/brief_read.py": "97d4b4606733d2d214c404278b52f1f65ed46f6c33c8f57c96d7015ba3d01d44",
    "factory/test_brief_paths.py": "153a33e785162e8e8641d30fef308dc51e37a7d6f27a64044b49243664cb5ca0",
    "llm-dlc/tools/test_brief_intake.py": "39db9c563776ca48de6bee659446ab36728a56739c09e8170bab51a0e8a6b7e9",
    "replays/brief-paths/made-up-move.json": "548586edfea509c4e7aaee8df5eb2baefa0db56d299660a48a44c10d9fb8d871"
  },
  "id": "brief-planning-paths",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "Separate draft parsing and definition building from delivery. Read both accepted folders, preserve recorded attachment paths and reject competing edits. A disposable queue resumes an interrupted admission, amends the definition and retries without a second confirmation. The watched inbox stays in place.",
  "title": "Keep brief approvals pinned across a change of destination"
}
```
