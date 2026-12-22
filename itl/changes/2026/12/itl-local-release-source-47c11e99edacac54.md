# Refresh the release source label when tracked engine files change

Cargo could compile a local Rust edit while reusing a clean source label from a previous release build. The release build now watches the tracked engine files without watching Cargo's own build output. A disposable Cargo project using this build script reported local changes after an edit and returned to the clean label after a revert.

- [build.rs](../../../../engine/cli/build.rs)
- [adoption.rs](../../../../engine/cli/tests/adoption.rs)

```json
{
  "evidence": {
    "engine/cli/build.rs": "219579c5874a6a2acb65a1805a94b9ab3ceaa0c4aa842c026390484dca096a7e",
    "engine/cli/tests/adoption.rs": "4e477a46a0dca6f03080fb446e8a7a3a3298dd4d4f0d3d976268e1c6fbc2ad2a"
  },
  "id": "itl-local-release-source",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "Cargo could compile a local Rust edit while reusing a clean source label from a previous release build. The release build now watches the tracked engine files without watching Cargo's own build output. A disposable Cargo project using this build script reported local changes after an edit and returned to the clean label after a revert.",
  "title": "Refresh the release source label when tracked engine files change"
}
```
