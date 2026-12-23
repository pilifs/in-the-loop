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

```json
{
  "evidence": {
    "engine/cli/src/capture.rs": "2e447499295b6fd4a994f463e4889d7018b1365f22068c4f6a903446125f37f3",
    "engine/cli/src/events.rs": "4c83c0665d507d19f449dc559b7c3c9a639dc7349e9a4f64c6c661b0f8188819",
    "engine/cli/src/events/hooks/caller.rs": "9ede0f86e0dc7bf386156bd18e594308c2af6054acaf9fec3cef019c11ce6c88",
    "engine/cli/src/sessions.rs": "85f127ffc03dcb965f896336713d302d7b3f9aa73ee685ab4cd55aa0f835a6a9",
    "engine/cli/tests/agents.rs": "4fdc4cac0fdc94b20bc385365782838c4bfb7e64cfdfceeb42a987f5bebaae25",
    "engine/local/src/lib.rs": "6f6e3841f9ba48d23bdd4905f888e46e9b8ae45b83c1fddb88f2d5b7d6e7a33f",
    "engine/python/factory_launch.py": "5a50b6523f20d10d03e98a74104cf79dd213078f7bfd850579076d37497d79bb",
    "jobs/pipeline.py": "044320f048ff5d06ada1c077552ef4ca5beda9a955b983f82979391cc7250f13"
  },
  "id": "agent-commands",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "What a recorded agent runs joins its session without an ID or a prefix. itl takes the nearest agent among the parent processes and reads the conversation from its variables. A command under itl run becomes an invocation there. An appended event gets a note of the session, in Codex and agy also of the tool call. The note stays beside the event, so retries still match. This repository's tools ask itl once as they start. In Codex, a history that the sandbox blocks no longer hides the output of a failed test. Recording stays off here until someone switches it on.",
  "title": "Let an agent's commands join its session"
}
```
