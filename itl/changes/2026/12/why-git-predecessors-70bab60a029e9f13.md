# Trace ordinary Git commits and their recorded predecessors

The optional commit report joins Git operations to verified calls, follows direct rewrite records without carrying over review coverage, and resolves saved parents in registered jj workspaces.

- [commit_race.rs](../../../../engine/cli/tests/agents/commit_race.rs)
- [git_observation.rs](../../../../engine/cli/tests/agents/git_observation.rs)
- [line_move.rs](../../../../engine/cli/tests/agents/line_move.rs)
- [noncolocated.rs](../../../../engine/cli/tests/agents/noncolocated.rs)

```json
{
  "evidence": {
    "engine/cli/tests/agents/commit_race.rs": "84aaa1d7e41148fa419448cddb31125cec2dfbbf98881e688eed22e7c4a3b5b5",
    "engine/cli/tests/agents/git_observation.rs": "f5f67242ecc12b9252e444c27e6eb208726277eb33a604158a77266fd1bbc677",
    "engine/cli/tests/agents/line_move.rs": "648c33a56200bfb310c9f7e7c3383d49904a7433593f0b176dc151dc6ee3ba82",
    "engine/cli/tests/agents/noncolocated.rs": "7faae94ba3e16bcadd032ae08a47d5e5d14e6f5f73af15ae45d52ffe528ac385"
  },
  "id": "why-git-predecessors",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "The optional commit report joins Git operations to verified calls, follows direct rewrite records without carrying over review coverage, and resolves saved parents in registered jj workspaces.",
  "title": "Trace ordinary Git commits and their recorded predecessors"
}
```
