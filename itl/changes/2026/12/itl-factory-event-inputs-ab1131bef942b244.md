# Read selected event sources when reopening factory history

Intake, discovery, merge rounds and releases replay from selected events. Capture and writer imports request the sources they can match. Missing claim records still fail registration checks and foreign selections cannot interrupt a discovery roster.

- [client_events.py](../../../../llm-dlc/tools/client_events.py)
- [discovery_events.py](../../../../llm-dlc/tools/discovery_events.py)
- [factory_events.py](../../../../llm-dlc/tools/factory_events.py)
- [intake_events.py](../../../../llm-dlc/tools/intake_events.py)
- [round_events.py](../../../../llm-dlc/tools/round_events.py)
- [round_plans.py](../../../../llm-dlc/tools/round_plans.py)
- [test_factory_events.py](../../../../llm-dlc/tools/test_factory_events.py)
- [test_round_events.py](../../../../llm-dlc/tools/test_round_events.py)
- [writer_events.py](../../../../llm-dlc/tools/writer_events.py)

```json
{
  "brief": "getintheloop-events-north-star",
  "evidence": {
    "llm-dlc/tools/client_events.py": "83a00ea13dcb4af8504d3c1430f86780d818ba054fead1358b4acd6e40a66ed7",
    "llm-dlc/tools/discovery_events.py": "fece2aa3e5bb4f6c8a23147a5067e5ec47a73054f2528b1d726719795fa0bae0",
    "llm-dlc/tools/factory_events.py": "4a550577a63badbb33898e9e359c2c75cecc481cb3a6c2a3f3a24f974645b9d4",
    "llm-dlc/tools/intake_events.py": "941cc7f74dcd5362d611bed6e2a1c35546a87f81ae2bc2ba9d9e3d27a5aa6c86",
    "llm-dlc/tools/round_events.py": "2d8539f7ca8380cfb9d9d4c6dd93f655213003ab553d1a0f3b14427f48162bcf",
    "llm-dlc/tools/round_plans.py": "21eeeff044f1c2a99d7cdac35cdec1e4c8bcc2e84c2ce3a6a114ef39ce3f508b",
    "llm-dlc/tools/test_factory_events.py": "33939d84e8e04949606d01cafcb6be660a1c5747c54b6e7714ebe5c8d0ebace3",
    "llm-dlc/tools/test_round_events.py": "60fb82bef06f4b13baad22ce191248878d271042b12ccded8e29324dfb3a8ec3",
    "llm-dlc/tools/writer_events.py": "bd8120c5c9e077dc7f06f255d9ef0f888f84bab8380e48fac8a5b402b1d0bc8b"
  },
  "id": "itl-factory-event-inputs",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "Intake, discovery, merge rounds and releases replay from selected events. Capture and writer imports request the sources they can match. Missing claim records still fail registration checks and foreign selections cannot interrupt a discovery roster.",
  "title": "Read selected event sources when reopening factory history"
}
```
