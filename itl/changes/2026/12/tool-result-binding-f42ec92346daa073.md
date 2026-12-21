# Follow only the conversation binding cited by a client result

The tool reader and factory agree when a client result names the supplied context directly. The disposable demo follows each commit to the tool report and checks its event IDs against the client observations.

- [turns.rs](../../../../engine/cli/src/events/turns.rs)
- [adoption.rs](../../../../engine/cli/tests/adoption.rs)
- [event_demo.py](../../../../llm-dlc/tools/event_demo.py)

```json
{
  "brief": "getintheloop-events-north-star",
  "evidence": {
    "engine/cli/src/events/turns.rs": "cfe5536805c28fac2dd510a1e86f5e2207493e0256d56d7d4acce65c6b48cc6f",
    "engine/cli/tests/adoption.rs": "9b81f3007c6a4e10241d0dd2280b1e1f43a75a5f0118aa5ed49cd45a083f20ec",
    "llm-dlc/tools/event_demo.py": "21625221de13f81d3d1dd99c7ecc0b893526fe1ca55ad1e0dc2c2b70d12678ee"
  },
  "id": "tool-result-binding",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "The tool reader and factory agree when a client result names the supplied context directly. The disposable demo follows each commit to the tool report and checks its event IDs against the client observations.",
  "title": "Follow only the conversation binding cited by a client result"
}
```
