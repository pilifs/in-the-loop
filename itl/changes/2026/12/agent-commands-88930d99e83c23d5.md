# Let an agent's commands join its session

What a recorded agent runs joins its session without an ID or a prefix. itl takes the nearest agent among the parent processes and reads the conversation from its variables. A command under itl run becomes an invocation there. An appended event gets a note of the session, in Codex and agy also of the tool call. The note stays beside the event, so retries still match. This repository's tools ask itl once as they start. In Codex, a history that the sandbox blocks no longer hides the output of a failed test. Recording stays off here until someone switches it on.

- [capture.rs](../../../../engine/cli/src/capture.rs)
- [events.rs](../../../../engine/cli/src/events.rs)
- [caller.rs](../../../../engine/cli/src/events/hooks/caller.rs)
- [sessions.rs](../../../../engine/cli/src/sessions.rs)
- [agents.rs](../../../../engine/cli/tests/agents.rs)
- [lib.rs](../../../../engine/local/src/lib.rs)
- [factory_launch.py](../../../../engine/python/factory_launch.py)
- [pipeline.py](../../../../jobs/pipeline.py)
- [Previous change](../../2026/12/agent-commands-fd9d476c1fdc58d3.md)

```json
{
  "evidence": {
    "engine/cli/src/capture.rs": "2e447499295b6fd4a994f463e4889d7018b1365f22068c4f6a903446125f37f3",
    "engine/cli/src/events.rs": "5c1f757b69cba40543a1c6c850c4dbe93633f14d9c06f172e430f38af7b786c5",
    "engine/cli/src/events/hooks/caller.rs": "9ede0f86e0dc7bf386156bd18e594308c2af6054acaf9fec3cef019c11ce6c88",
    "engine/cli/src/sessions.rs": "85f127ffc03dcb965f896336713d302d7b3f9aa73ee685ab4cd55aa0f835a6a9",
    "engine/cli/tests/agents.rs": "23185fc7749115014fa524980526db44aee182acaffa3ab2a77af7b2d921b1cf",
    "engine/local/src/lib.rs": "6f6e3841f9ba48d23bdd4905f888e46e9b8ae45b83c1fddb88f2d5b7d6e7a33f",
    "engine/python/factory_launch.py": "5a50b6523f20d10d03e98a74104cf79dd213078f7bfd850579076d37497d79bb",
    "jobs/pipeline.py": "ea4eecc8720284c5154b5e6a92ab75ee47b53dcd46d2dc3ccf4ddddaa96adc1d"
  },
  "id": "agent-commands",
  "kind": "capability",
  "previous": "itl/changes/2026/12/agent-commands-fd9d476c1fdc58d3.md",
  "schema": "itl-change/v1",
  "scope": "What a recorded agent runs joins its session without an ID or a prefix. itl takes the nearest agent among the parent processes and reads the conversation from its variables. A command under itl run becomes an invocation there. An appended event gets a note of the session, in Codex and agy also of the tool call. The note stays beside the event, so retries still match. This repository's tools ask itl once as they start. In Codex, a history that the sandbox blocks no longer hides the output of a failed test. Recording stays off here until someone switches it on.",
  "title": "Let an agent's commands join its session"
}
```
