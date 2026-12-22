# Set up a project with itl init

itl init now adds a short guide to recording and a settings file, then lists what is left to do in that project: point others to the guide, commit, record a quick check and link it. It names the branch or jj, keeps existing files and commits nothing. Run it again to see what is left. The old guide described only questions about saved inventories. A repository is one project by default, even a monorepo. A test runs every command in the guide.

- [init.rs](../../../../engine/cli/src/init.rs)
- [guide.md](../../../../engine/cli/src/init/guide.md)
- [adoption.rs](../../../../engine/cli/tests/adoption.rs)

```json
{
  "evidence": {
    "engine/cli/src/init.rs": "20d237341cfe472dd8014657b438c0696756186a73a2735c85763d774a8dcfc1",
    "engine/cli/src/init/guide.md": "f7bfdfca15ab7eae8f6dc536df97b52d1bc5895a30b317106ea2880cbaa72f5c",
    "engine/cli/tests/adoption.rs": "cab0183832672c145d2ba4878366407e2cfa9e277d0b20f414a2b636b87be91d"
  },
  "id": "itl-project-setup",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "itl init now adds a short guide to recording and a settings file, then lists what is left to do in that project: point others to the guide, commit, record a quick check and link it. It names the branch or jj, keeps existing files and commits nothing. Run it again to see what is left. The old guide described only questions about saved inventories. A repository is one project by default, even a monorepo. A test runs every command in the guide.",
  "title": "Set up a project with itl init"
}
```
