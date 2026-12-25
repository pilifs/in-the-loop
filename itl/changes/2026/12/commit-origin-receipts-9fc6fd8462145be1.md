# Pin commit provenance across worktrees and replay it

A shared landing can explain an absent Git object. Pending tool calls stay visible until normal capture. The v2 report ties writer evidence to registered histories and checks for withdrawals on replay.

- [live.rs](../../../../engine/cli/src/provenance/live.rs)
- [replay.rs](../../../../engine/cli/src/provenance/live/replay.rs)
- [agents.rs](../../../../engine/cli/tests/agents.rs)
- [work.rs](../../../../engine/cli/tests/work.rs)
- [landing_relay.py](../../../../factory/landing/landing_relay.py)
- [test_commit_origin.py](../../../../factory/test_commit_origin.py)
- [Previous change](../../2026/12/commit-origin-receipts-b9bcacab505dec99.md)

```json
{
  "evidence": {
    "engine/cli/src/provenance/live.rs": "5923e1c9279fe9d67523f238969c698ebaf5c77e869788eea933a1bbe63b7ec2",
    "engine/cli/src/provenance/live/replay.rs": "3f23919d34166a8484a25bb3416098d0f732fad9f048a4e4052b06bcb254223d",
    "engine/cli/tests/agents.rs": "b10ffcde40e1cfea5f707fd00967b436ccc8ae2c2a2a3df8af0f30393a553c38",
    "engine/cli/tests/work.rs": "23f12ee016e9cd3d16463dbc7136c122d5efb61fe00b53d98913f556bee66da9",
    "factory/landing/landing_relay.py": "e5f087cfe54b72929d794881a4e0dfb4cadb92f47de845d0d54d89bc2fd879a0",
    "factory/test_commit_origin.py": "c5eb0f10722cc571e3310aeb2fea7cf395e98d34ddee5c7b93835b8f2ab0b7f1"
  },
  "id": "commit-origin-receipts",
  "kind": "capability",
  "previous": "itl/changes/2026/12/commit-origin-receipts-b9bcacab505dec99.md",
  "schema": "itl-change/v1",
  "scope": "A shared landing can explain an absent Git object. Pending tool calls stay visible until normal capture. The v2 report ties writer evidence to registered histories and checks for withdrawals on replay.",
  "title": "Pin commit provenance across worktrees and replay it"
}
```
