# Follow recorded tool outcomes from a commit

Use itl why --tools or history.contributions(tools=True) to inspect calls across the contributing steps at a single journal revision. The factory walkthrough checks the tool identities against the submitting client.

- [turns.rs](../../../../engine/cli/src/events/turns.rs)
- [sessions.rs](../../../../engine/cli/src/sessions.rs)
- [adoption.rs](../../../../engine/cli/tests/adoption.rs)
- [itl_events.py](../../../../engine/python/itl_events.py)
- [event_demo.py](../../../../llm-dlc/tools/event_demo.py)

```json
{
  "brief": "getintheloop-events-north-star",
  "evidence": {
    "engine/cli/src/events/turns.rs": "c3f4cdce6cf12d91348c195a6452b9592ad70a06f7b04619b495a1235e7a86c5",
    "engine/cli/src/sessions.rs": "1eed68946948a6900d9459f66b4b7b9a8939a14b40afdf176a958d9f7f93b590",
    "engine/cli/tests/adoption.rs": "bd96445863b705135b76c5fa0f35d791d617b26b3d6087d7accf0c1c26df84a7",
    "engine/python/itl_events.py": "1c6cc13994fc0ad048b1efd217e8f669936ccc19cd1cccc2a24a119f9f3558ce",
    "llm-dlc/tools/event_demo.py": "898c7e501d9dcdf83b34f9f259587f6292669353af6fdbc26d2f7c6a7701eaba"
  },
  "id": "itl-commit-tool-history",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "Use itl why --tools or history.contributions(tools=True) to inspect calls across the contributing steps at a single journal revision. The factory walkthrough checks the tool identities against the submitting client.",
  "title": "Follow recorded tool outcomes from a commit"
}
```
