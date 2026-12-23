# Record Claude Code, Codex and agy sessions of a repository without a prefix

itl agents on now sets up each of the three clients on the PATH. Codex runs the hook only after its user has approved it, and itl agents shows when that is missing. A failed command never reads as a success. Codex does not say how a shell command ended, so its result shows as not reported. agy calls a failed command done, so its result comes from the exit status that agy writes above the output, also with itl run --tools agy. agy reports no prompts, compactions or end of a session, and the history does not guess them.

- [README.md](../../../../engine/cli/README.md)
- [agents.rs](../../../../engine/cli/src/agents.rs)
- [agy.rs](../../../../engine/cli/src/events/agy.rs)
- [hooks.rs](../../../../engine/cli/src/events/hooks.rs)
- [agents.rs](../../../../engine/cli/tests/agents.rs)
- [Previous change](../../2026/12/agent-hooks-72af6adf6b323fe8.md)

```json
{
  "evidence": {
    "engine/cli/README.md": "a2bb71a8c4f520e607c29a73c006ba80805be869f88eadd919ae2d1f0ce692e1",
    "engine/cli/src/agents.rs": "c8f17e8b3770c69b395d0ae5780fb1507e373666b3dd06f117aa36c57afc65e6",
    "engine/cli/src/events/agy.rs": "7be97325479371be9009d50911baa5e3870d6820bd83913ad9fb4f9e86136e2b",
    "engine/cli/src/events/hooks.rs": "00f1652454542f77d7a3bc52b061e10a1a8a51c7c6f793890edb860c7097950e",
    "engine/cli/tests/agents.rs": "b8d8bdebbc1507823659b527067efa1d94be9ef7d02b268498988cb7d51bb0be"
  },
  "id": "agent-hooks",
  "kind": "capability",
  "previous": "itl/changes/2026/12/agent-hooks-72af6adf6b323fe8.md",
  "schema": "itl-change/v1",
  "scope": "itl agents on now sets up each of the three clients on the PATH. Codex runs the hook only after its user has approved it, and itl agents shows when that is missing. A failed command never reads as a success. Codex does not say how a shell command ended, so its result shows as not reported. agy calls a failed command done, so its result comes from the exit status that agy writes above the output, also with itl run --tools agy. agy reports no prompts, compactions or end of a session, and the history does not guess them.",
  "title": "Record Claude Code, Codex and agy sessions of a repository without a prefix"
}
```
