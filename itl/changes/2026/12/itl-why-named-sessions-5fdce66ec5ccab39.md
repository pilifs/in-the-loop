# Preserve session evidence when a journal path cannot be printed

Omit only the path if its bytes do not fit in JSON. Read one pack of hook events at a time to find the turn and retain only turns that could overlap the commit second.

- [README.md](../../../../engine/cli/README.md)
- [hooks.rs](../../../../engine/cli/src/events/hooks.rs)
- [named.rs](../../../../engine/cli/src/named.rs)
- [agents.rs](../../../../engine/cli/tests/agents.rs)
- [Previous change](../../2026/12/itl-why-named-sessions-7570bab83c121867.md)

```json
{
  "evidence": {
    "engine/cli/README.md": "e54f2e01f95fc08123b484d79309bb4acced10c73fe5dafeb5e14a4194562bab",
    "engine/cli/src/events/hooks.rs": "01da65aede9b1399ac7bb5745fdfff1b2c0b34606ae6d74ad792281783bbf03e",
    "engine/cli/src/named.rs": "43cf6902d0d34cd194576ce553fd158eb0a1c948088be6f44d85decc3f5ce469",
    "engine/cli/tests/agents.rs": "90923f5e025ce072effa0cf4fd58ad4274ed7bdc43d273805b542f50548dc4a5"
  },
  "id": "itl-why-named-sessions",
  "kind": "correction",
  "previous": "itl/changes/2026/12/itl-why-named-sessions-7570bab83c121867.md",
  "schema": "itl-change/v1",
  "scope": "Omit only the path if its bytes do not fit in JSON. Read one pack of hook events at a time to find the turn and retain only turns that could overlap the commit second.",
  "title": "Preserve session evidence when a journal path cannot be printed"
}
```
