# Keep agent identities separate across clients and upgrades

Claude-only readers could consume Codex and agy queue files under the wrong client. Give the newer entries their own format. Separate child tool calls and turns, attach late finishes to their original call and leave unrelated Antigravity commands disabled. Check local recording before buffering tool output, read each message once and bound Codex approval replies.

- [approval.rs](../../../../engine/cli/src/agents/approval.rs)
- [settings.rs](../../../../engine/cli/src/agents/settings.rs)
- [hooks.rs](../../../../engine/cli/src/events/hooks.rs)
- [turns.rs](../../../../engine/cli/src/events/turns.rs)
- [agents.rs](../../../../engine/cli/tests/agents.rs)
- [README.md](../../../../engine/local/README.md)

```json
{
  "evidence": {
    "engine/cli/src/agents/approval.rs": "6dc48c4e8262b86331289a05fa31da7089ca91c7a8203047ec0fa04f8fe23d3b",
    "engine/cli/src/agents/settings.rs": "4070f3770047e2ae22d261c97996d6b0d186619f1e8ffb8ac4e1518dbd19620b",
    "engine/cli/src/events/hooks.rs": "9ec05a98d77f9bdbce40c963646b3fff8b0a7ff1e2675d415559db9a8afcc056",
    "engine/cli/src/events/turns.rs": "0fea7d6d5becfebda74a51a9d71674df2da24129e7fb5954deb26694ec5c3c63",
    "engine/cli/tests/agents.rs": "c7eef75f82fb2498cf50d556133c900b346ac0cd8e9732ff5f05c68b1d45ed46",
    "engine/local/README.md": "0725647c87c290286e82f36b1b0361597c9567acf7b68b4da77130eee127bd00"
  },
  "id": "multi-client-hook-review",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "Claude-only readers could consume Codex and agy queue files under the wrong client. Give the newer entries their own format. Separate child tool calls and turns, attach late finishes to their original call and leave unrelated Antigravity commands disabled. Check local recording before buffering tool output, read each message once and bound Codex approval replies.",
  "title": "Keep agent identities separate across clients and upgrades"
}
```
