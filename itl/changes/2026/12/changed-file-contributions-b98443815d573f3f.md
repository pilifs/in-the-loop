# Find possible contributions across a commit’s changed files

The optional live Git comparison matches recorded output bytes to paths changed since each invocation’s own parent. Only a person can confirm the suggested links.

- [changed.rs](../../../../engine/adapters/src/git/changed.rs)
- [README.md](../../../../engine/cli/README.md)
- [sessions.rs](../../../../engine/cli/src/sessions.rs)
- [adoption.rs](../../../../engine/cli/tests/adoption.rs)

```json
{
  "brief": "getintheloop-events-north-star",
  "evidence": {
    "engine/adapters/src/git/changed.rs": "2c244b669293a9479fc18624733e4bb70f51b45fec2332ff16ce910206c7d6b7",
    "engine/cli/README.md": "d9ae16f916e1fc1f5a180fde68e79a251080aea2a8f04586d41947c971e8b174",
    "engine/cli/src/sessions.rs": "72e6907fecf057067a6ad9dcaa4ffed33f400f95bfb0eab2d595ebd880a55da5",
    "engine/cli/tests/adoption.rs": "5ac38fe90509a82e332ac1111c308e81c14ff6ebac7a088c3f659f8f7b5c0a60"
  },
  "id": "changed-file-contributions",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "The optional live Git comparison matches recorded output bytes to paths changed since each invocation’s own parent. Only a person can confirm the suggested links.",
  "title": "Find possible contributions across a commit’s changed files"
}
```
