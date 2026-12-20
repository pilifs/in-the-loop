# Follow a writer reservation through its client attempts

A controller can record its exact start and factory session in the agent worktree. The offline legs view follows that binding through client activity while keeping the controller exit separate.

- [event_demo.py](../../../../llm-dlc/tools/event_demo.py)
- [run_events.py](../../../../llm-dlc/tools/run_events.py)
- [test_factory_events.py](../../../../llm-dlc/tools/test_factory_events.py)

```json
{
  "brief": "getintheloop-events-north-star",
  "evidence": {
    "llm-dlc/tools/event_demo.py": "328f7b59c6e089010f382b23b8b9b8cda58ae1fad6047161ed7b086a99f0e53c",
    "llm-dlc/tools/run_events.py": "4392185fa8fbd777d742e4b6ccefe0ecbd88e3cc4b3c3e2a49344148e511ae62",
    "llm-dlc/tools/test_factory_events.py": "541f25aa752e877a5b3adeb95a3118be01c5a3aca9cc94bc72cf1b55395e9f41"
  },
  "id": "writer-controller-turn-events",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "A controller can record its exact start and factory session in the agent worktree. The offline legs view follows that binding through client activity while keeping the controller exit separate.",
  "title": "Follow a writer reservation through its client attempts"
}
```
