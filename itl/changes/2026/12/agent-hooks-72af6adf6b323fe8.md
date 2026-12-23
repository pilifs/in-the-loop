# Record Claude Code sessions of a repository without a prefix

itl agents on adds one hook to the user's own Claude Code settings and switches recording on for a repository and its worktrees. A conversation is one session, also after a resume, with its turns, tool kinds and results. No prompt, answer, command, file name or output is kept. The hook always succeeds, so a missing, broken or older itl changes nothing for the agent. The write at the end of a turn grows with the history and must get much cheaper before any serious release.

- [agents.rs](../../../../engine/cli/src/agents.rs)
- [hooks.rs](../../../../engine/cli/src/events/hooks.rs)
- [agents.rs](../../../../engine/cli/tests/agents.rs)
- [README.md](../../../../engine/local/README.md)

```json
{
  "evidence": {
    "engine/cli/src/agents.rs": "8d289e948246ae95acdb0c181409351e051a3c757ebadd2376c27c23b04fc8ae",
    "engine/cli/src/events/hooks.rs": "70a9e9ab7f615874194c9b5599ad0d8f0d885fd31b58612c77894a8f72a249ba",
    "engine/cli/tests/agents.rs": "d05a30006d613da27433e2fa89c8a1628766f34e8f1814e403530935177245a3",
    "engine/local/README.md": "9100d696a662e89a2aa8ad7983512d7965a2965170f35aad62ed591c44107e44"
  },
  "id": "agent-hooks",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "itl agents on adds one hook to the user's own Claude Code settings and switches recording on for a repository and its worktrees. A conversation is one session, also after a resume, with its turns, tool kinds and results. No prompt, answer, command, file name or output is kept. The hook always succeeds, so a missing, broken or older itl changes nothing for the agent. The write at the end of a turn grows with the history and must get much cheaper before any serious release.",
  "title": "Record Claude Code sessions of a repository without a prefix"
}
```
