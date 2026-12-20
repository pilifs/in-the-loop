# Record tool activity while relaying a client’s JSON output

Use itl run --tools with Codex, Claude Code or agy to observe one turn and its process outcome together. Session views distinguish the wrapper’s observations from declared imports and keep tool capture failures separate from successful files.

- [harness.rs](../../../../engine/adapters/src/harness.rs)
- [README.md](../../../../engine/cli/README.md)
- [stream.rs](../../../../engine/cli/src/events/stream.rs)
- [adoption.rs](../../../../engine/cli/tests/adoption.rs)

```json
{
  "brief": "getintheloop-events-north-star",
  "evidence": {
    "engine/adapters/src/harness.rs": "317930bbbd5244c83669979398e9f9deb46870ae0c5379728bc6b492c5565a79",
    "engine/cli/README.md": "442f2551cdba9b9e4aad11195aa975ac76832d0116f365b0b9a0eec18f4efee3",
    "engine/cli/src/events/stream.rs": "05f47b47e9a0522963623730f9f10481d7da92680046705a11bc92440abac1f0",
    "engine/cli/tests/adoption.rs": "594c184bff7a68a4dcb8eb52399ae40564470049a5eb929fe5b5c1baae84bc63"
  },
  "id": "foreground-tool-observations",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "Use itl run --tools with Codex, Claude Code or agy to observe one turn and its process outcome together. Session views distinguish the wrapper’s observations from declared imports and keep tool capture failures separate from successful files.",
  "title": "Record tool activity while relaying a client’s JSON output"
}
```
