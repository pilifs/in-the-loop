# Read repositories with Git 2.43

Ubuntu 24.04 ships Git 2.43.0, which rejects the option that turned off lazy fetches. Every itl command that reads a repository failed there, and itl run launched its command without recording it. The reader now asks through the environment and clears a configured bundle address. An older Git still contacts nothing when a partial clone lacks an object.

- [git.rs](../../../../engine/adapters/src/git.rs)
- [adoption.rs](../../../../engine/cli/tests/adoption.rs)

```json
{
  "evidence": {
    "engine/adapters/src/git.rs": "631d04d4965dea823e5a6da34d697a9f72b797543cbe4d3022315089c1ef783c",
    "engine/cli/tests/adoption.rs": "1912123a30cde3995ffa5c6f7a4a46c382c4eb45b53f8092f517d494744d775c"
  },
  "id": "itl-older-git",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "Ubuntu 24.04 ships Git 2.43.0, which rejects the option that turned off lazy fetches. Every itl command that reads a repository failed there, and itl run launched its command without recording it. The reader now asks through the environment and clears a configured bundle address. An older Git still contacts nothing when a partial clone lacks an object.",
  "title": "Read repositories with Git 2.43"
}
```
