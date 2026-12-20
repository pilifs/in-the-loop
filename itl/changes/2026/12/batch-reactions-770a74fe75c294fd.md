# Record live events together and isolate independent reactions

One source batch commits before dispatch. Only fresh events reach the subscriptions fixed for that call. A callback exception leaves a recorded failure and other handlers can still complete.

- [adoption.rs](../../../../engine/cli/tests/adoption.rs)
- [events.md](../../../../engine/python/events.md)
- [itl_events.py](../../../../engine/python/itl_events.py)

```json
{
  "brief": "getintheloop-events-north-star",
  "evidence": {
    "engine/cli/tests/adoption.rs": "4c354a5f84a989cc9f64be0d57a3aa8f5214a8dbc79f94627209988ed65d30c7",
    "engine/python/events.md": "2110be702835515bf55df8083b6e62008af66811266068489d29b9587f1a2ecd",
    "engine/python/itl_events.py": "1eae6c6876dd606803c48a26c9da4d0a06ec8df22033b740b851e767407d3dcd"
  },
  "id": "batch-reactions",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "One source batch commits before dispatch. Only fresh events reach the subscriptions fixed for that call. A callback exception leaves a recorded failure and other handlers can still complete.",
  "title": "Record live events together and isolate independent reactions"
}
```
