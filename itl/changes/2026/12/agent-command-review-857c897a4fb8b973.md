# Keep agent calls connected when their hooks arrive late

Following an event back now includes the tool calls of earlier inputs even when the hook queue emptied later. An unrelated declaration or invocation cannot stand in for a missing call. Comparison and inference distinguish commands from agents before an exit is recorded. Automatic discovery skips checkout-local programs, tests and opted-out sessions and requires a session ID. Both pipeline entry points share the same checks. The session check tests the access a writer needs.

- [events.rs](../../../../engine/cli/src/events.rs)
- [hooks.rs](../../../../engine/cli/src/events/hooks.rs)
- [inference.rs](../../../../engine/cli/src/inference.rs)
- [report.rs](../../../../engine/cli/src/report.rs)
- [agents.rs](../../../../engine/cli/tests/agents.rs)
- [lib.rs](../../../../engine/local/src/lib.rs)
- [factory_launch.py](../../../../engine/python/factory_launch.py)
- [test_managed_recording.py](../../../../llm-dlc/tools/test_managed_recording.py)
- [pipeline.py](../../../../verification/pipeline.py)

```json
{
  "evidence": {
    "engine/cli/src/events.rs": "8da8170871e83709a80eda90b0092023f0c7c6d29f3ccbe26e9ebdb54d295979",
    "engine/cli/src/events/hooks.rs": "2646cdd248b19dbfb62f6273d26ad4ad4192f0eee4f59aabf510edb7660fdec0",
    "engine/cli/src/inference.rs": "add6db9145a7c221f121cf8621fd173fc8276090e94cb948e363b17aafffd6b6",
    "engine/cli/src/report.rs": "41a6811d08d62f6cce22d58c86698d679e9d3142d378fb3dfdbcc443d87e1148",
    "engine/cli/tests/agents.rs": "9c18ff5004fc6a9bc6595565f8d3f226a838fced4001031b93c5eec1cd839546",
    "engine/local/src/lib.rs": "2154e6b284703e93f76f98a489f9d34279506e7544cc04687d8d01768895d27d",
    "engine/python/factory_launch.py": "fd55ae7ae98c9ef23d3076132e812340f4719f796ea772b63dfde13f88a397a5",
    "llm-dlc/tools/test_managed_recording.py": "43a4ea2ef1ff1f2e701b29ed7f0318d3f054a31a47ff15c335aa1701d2ca17c8",
    "verification/pipeline.py": "f81ddd5abf8cb470cd369f9f5c0d132dfb1cfaf5f24fb8b5cd30ffe86615821e"
  },
  "id": "agent-command-review",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "Following an event back now includes the tool calls of earlier inputs even when the hook queue emptied later. An unrelated declaration or invocation cannot stand in for a missing call. Comparison and inference distinguish commands from agents before an exit is recorded. Automatic discovery skips checkout-local programs, tests and opted-out sessions and requires a session ID. Both pipeline entry points share the same checks. The session check tests the access a writer needs.",
  "title": "Keep agent calls connected when their hooks arrive late"
}
```
