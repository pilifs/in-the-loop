# Confirm several contributing steps in one journal update

A developer can link specific steps across sessions to one commit and still withdraw each assertion independently. A retry keeps the active assertion IDs.

- [README.md](../../../../engine/cli/README.md)
- [sessions.rs](../../../../engine/cli/src/sessions.rs)
- [adoption.rs](../../../../engine/cli/tests/adoption.rs)
- [payload.rs](../../../../engine/local/src/payload.rs)

```json
{
  "brief": "getintheloop-events-north-star",
  "evidence": {
    "engine/cli/README.md": "bbbbd3e9518e5ee365378a0360a0e64dbe2e0bb27e709a24d5953f4b32de38ff",
    "engine/cli/src/sessions.rs": "46b70897dec08de524a50be1e46f0620ee7223eec0ba0303219fabb793034e80",
    "engine/cli/tests/adoption.rs": "8c2d014b124a1e9a65bb7dc10c5242a0480e89933583220bd324489d904f4f64",
    "engine/local/src/payload.rs": "170879349bb04bd20c5c9604d9dd7725f35a1fdd02f2af498be664d9ca2caca7"
  },
  "id": "itl-link-selected-invocations",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "A developer can link specific steps across sessions to one commit and still withdraw each assertion independently. A retry keeps the active assertion IDs.",
  "title": "Confirm several contributing steps in one journal update"
}
```
