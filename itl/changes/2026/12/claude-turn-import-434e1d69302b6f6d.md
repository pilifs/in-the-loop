# Follow Claude Code tools from a recorded invocation

A private import pairs parallel calls with their top-level results by ID. Each result keeps its position and category while custom tool names, provider identifiers and text stay out of the journal.

- [README.md](../../../../engine/cli/README.md)
- [claude.rs](../../../../engine/cli/src/events/claude.rs)
- [stream.rs](../../../../engine/cli/src/events/stream.rs)
- [adoption.rs](../../../../engine/cli/tests/adoption.rs)

```json
{
  "brief": "getintheloop-events-north-star",
  "evidence": {
    "engine/cli/README.md": "b6e004110f61f12012252b70e987d79a0f991fd78db3feae2685feea3f04c18d",
    "engine/cli/src/events/claude.rs": "57695d0d02bcf320fa9d058ae3ae931ae6535ba75dd0c8281918fefd47c3f659",
    "engine/cli/src/events/stream.rs": "75d766258cca69059931a0f6f1157adfb0b264618ec505b684e7b7c740763ada",
    "engine/cli/tests/adoption.rs": "0bcb829afb078940f22a96d94a76d1b544299ca8ce4afbe7aa027889427bbdba"
  },
  "id": "claude-turn-import",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "A private import pairs parallel calls with their top-level results by ID. Each result keeps its position and category while custom tool names, provider identifiers and text stay out of the journal.",
  "title": "Follow Claude Code tools from a recorded invocation"
}
```
