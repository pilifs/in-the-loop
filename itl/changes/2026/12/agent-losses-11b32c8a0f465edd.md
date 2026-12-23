# Mark every agent event that gets lost

An event that a hook cannot save no longer disappears. The hook first creates an empty file in the queue, with the time, client and session in its name, and then writes the event into it. After ten seconds without a whole event, it counts as lost. This covers a full disk or queue, a message that breaks off, and a client that ends the hook at its limit, as Claude Code and Codex both do. itl agents shows the loss, and the history gets an EventLost and a gap. A call takes as long as before.

- [agents.rs](../../../../engine/cli/src/agents.rs)
- [hooks.rs](../../../../engine/cli/src/events/hooks.rs)
- [sessions.rs](../../../../engine/cli/src/sessions.rs)
- [agents.rs](../../../../engine/cli/tests/agents.rs)
- [agents.rs](../../../../engine/local/src/agents.rs)

```json
{
  "evidence": {
    "engine/cli/src/agents.rs": "d4b10346a0148c49f72aa60e336fee1173f6fae6c3a56f5f81d26de914761214",
    "engine/cli/src/events/hooks.rs": "022a4e4aa615916064642b9dbf4b5140952b9a67dae31d3228d36c9ff74285e3",
    "engine/cli/src/sessions.rs": "bdf783b678b23b49efab29559af5c548b8613342cabc5d92e1c233c9461910c1",
    "engine/cli/tests/agents.rs": "791b16c43a7c9f9ec9cfa65c86101685b0c39c2b6280f6780a4d2602be416aee",
    "engine/local/src/agents.rs": "163d5c5dc23aa9816839e431dd148f1f3b583ed6fcd5e3fc498bcd952fdcbcef"
  },
  "id": "agent-losses",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "An event that a hook cannot save no longer disappears. The hook first creates an empty file in the queue, with the time, client and session in its name, and then writes the event into it. After ten seconds without a whole event, it counts as lost. This covers a full disk or queue, a message that breaks off, and a client that ends the hook at its limit, as Claude Code and Codex both do. itl agents shows the loss, and the history gets an EventLost and a gap. A call takes as long as before.",
  "title": "Mark every agent event that gets lost"
}
```
