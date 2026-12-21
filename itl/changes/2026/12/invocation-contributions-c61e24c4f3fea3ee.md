# Trace individual contributions across agent sessions

Reopen a recent session with its handoffs and outcomes. Link only the steps that contributed to a commit, even when the session continues later.

- [sessions.rs](../../../../engine/cli/src/sessions.rs)
- [adoption.rs](../../../../engine/cli/tests/adoption.rs)

```json
{
  "brief": "getintheloop-events-north-star",
  "evidence": {
    "engine/cli/src/sessions.rs": "9c6216883d247e668ffffa33ce6d711f3e383c758f177461f00dfbc2facee8e1",
    "engine/cli/tests/adoption.rs": "938d6f69a2f405afc4f08bee66defc541a700685368c0baf29b5607bd1f7c2d7"
  },
  "id": "invocation-contributions",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "Reopen a recent session with its handoffs and outcomes. Link only the steps that contributed to a commit, even when the session continues later.",
  "title": "Trace individual contributions across agent sessions"
}
```
