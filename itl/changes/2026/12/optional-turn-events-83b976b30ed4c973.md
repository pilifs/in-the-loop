# Let an application keep running during an event recording outage

The factory checks for optional recording before dispatch. On a missing start it runs the client once without event references or stdout capture. The next turn can record again. A fresh Claude selection identifies the invocation to confirm. Strict launches still require durable starts.

- [capture.rs](../../../../engine/cli/src/capture.rs)
- [adoption.rs](../../../../engine/cli/tests/adoption.rs)
- [claude_events.py](../../../../llm-dlc/tools/claude_events.py)
- [feature-loop.sh](../../../../llm-dlc/tools/feature-loop.sh)
- [test_feature_loop.py](../../../../llm-dlc/tools/test_feature_loop.py)

```json
{
  "brief": "getintheloop-events-north-star",
  "evidence": {
    "engine/cli/src/capture.rs": "fd898323d000ed4aa21ef3c479fa8eea0b72b23d2f8da52c7d9a0941b3dcdb53",
    "engine/cli/tests/adoption.rs": "6fe1685ca20ee8862d30b0ac1cdb565e35ddd841bfcb6c8e7471fc7d187c9cac",
    "llm-dlc/tools/claude_events.py": "7b64e76d532788c9554622e40091b610ceba69f6152835b55079996bbf315d93",
    "llm-dlc/tools/feature-loop.sh": "e8666f8119e537330e09d3f28a5ef279ded934246dc47f719f4dc7bc444003fc",
    "llm-dlc/tools/test_feature_loop.py": "8665e5c2c969d04a6f120e29b2dbfa7b63aec8a51335dfcccfdc84f567bf8638"
  },
  "id": "optional-turn-events",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "The factory checks for optional recording before dispatch. On a missing start it runs the client once without event references or stdout capture. The next turn can record again. A fresh Claude selection identifies the invocation to confirm. Strict launches still require durable starts.",
  "title": "Let an application keep running during an event recording outage"
}
```
