# Follow recorded tool calls from a program

Read paired tool calls, missing observations and turn outcomes with itl show --tools --json or Events.tools. The Python checklist selects only observed failures and preserves completion order across revisions.

- [turns.rs](../../../../engine/cli/src/events/turns.rs)
- [sessions.rs](../../../../engine/cli/src/sessions.rs)
- [adoption.rs](../../../../engine/cli/tests/adoption.rs)
- [events.md](../../../../engine/python/events.md)
- [itl_events.py](../../../../engine/python/itl_events.py)

```json
{
  "brief": "getintheloop-events-north-star",
  "evidence": {
    "engine/cli/src/events/turns.rs": "492bc5945ca7cbb201b111fb310e8af61144f62b1c076244196bbd1cad51e3a5",
    "engine/cli/src/sessions.rs": "2505c4184dfe67513a26e3f8fbdafe45a6595dcf65bb461ffb346883cb1d0acd",
    "engine/cli/tests/adoption.rs": "5ca12f5f8a95744d0a745bb86c5cd2808479a7f003fea56ac6be8e95cfa24f85",
    "engine/python/events.md": "51fec6ff6d9b15da65ad5b596384ad704893f745691c7de4b4f2b86de3d4242a",
    "engine/python/itl_events.py": "35efb2651587bb9601f8dc7767de70bebfd306aa3f2a8ba6cdbd9b799d5bce74"
  },
  "id": "recorded-tool-reports",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "Read paired tool calls, missing observations and turn outcomes with itl show --tools --json or Events.tools. The Python checklist selects only observed failures and preserves completion order across revisions.",
  "title": "Follow recorded tool calls from a program"
}
```
