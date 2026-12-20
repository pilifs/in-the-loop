# Follow a tool call from an ordinary ITL session

The local CLI imports one declared Codex exec stream per invocation and displays tool outcomes from both declared streams and the live factory adapter. The session view keeps process status separate from the turn.

- [codex.rs](../../../../engine/cli/src/events/codex.rs)
- [adoption.rs](../../../../engine/cli/tests/adoption.rs)
- [event_demo.py](../../../../llm-dlc/tools/event_demo.py)

```json
{
  "brief": "getintheloop-events-north-star",
  "evidence": {
    "engine/cli/src/events/codex.rs": "a88853fff7885e9c5baa59984690347eb48feb9668511e1046959c9a313c57da",
    "engine/cli/tests/adoption.rs": "a14dd34c4ae112eda961e74485075e28538c0857dc87948b0ec492226a99cb6f",
    "llm-dlc/tools/event_demo.py": "90a4d405a469e852fbb019ace6e6c70fa0eab4b1acf8c7216d24677e07f338e7"
  },
  "id": "codex-turn-tools",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "The local CLI imports one declared Codex exec stream per invocation and displays tool outcomes from both declared streams and the live factory adapter. The session view keeps process status separate from the turn.",
  "title": "Follow a tool call from an ordinary ITL session"
}
```
