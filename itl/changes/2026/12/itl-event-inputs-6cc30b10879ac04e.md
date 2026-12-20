# Follow event inputs to sessions, commands, picks and commit assertions

The CLI and Python client return typed input references in their original order at one journal head. The factory demonstration uses them to recover the registration, invocation and context selection behind a plan check.

- [events.rs](../../../../engine/cli/src/events.rs)
- [adoption.rs](../../../../engine/cli/tests/adoption.rs)
- [itl_events.py](../../../../engine/python/itl_events.py)
- [event_demo.py](../../../../llm-dlc/tools/event_demo.py)

```json
{
  "brief": "getintheloop-events-north-star",
  "evidence": {
    "engine/cli/src/events.rs": "84bcec346beb9f81e924e055ca60219a1f1d2597c14f1d149d25a97b1869f921",
    "engine/cli/tests/adoption.rs": "e6aee997b7c0e445ea8c285e9432dfeb27fe351b29f7487dcd87c557b2be558d",
    "engine/python/itl_events.py": "161c7ca55f545af8c7c95a7f4d8f540c3cf562b9cfa6c5e4cb901c63b43f8aa7",
    "llm-dlc/tools/event_demo.py": "3bf638e9f1339a262fa504abafdea998b49be1d14af3c1b50ea27f727a8b9c1f"
  },
  "id": "itl-event-inputs",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "The CLI and Python client return typed input references in their original order at one journal head. The factory demonstration uses them to recover the registration, invocation and context selection behind a plan check.",
  "title": "Follow event inputs to sessions, commands, picks and commit assertions"
}
```
