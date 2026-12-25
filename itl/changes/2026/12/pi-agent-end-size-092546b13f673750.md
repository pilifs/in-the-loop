# Accept longer Pi agent_end lines in JSON streams

Pi repeats the messages of one attempt on its agent_end line. Import and capture accept up to 8 MiB there. Other lines keep the 2 MiB limit and the whole stream stays bounded at 32 MiB.

- [README.md](../../../../engine/cli/README.md)
- [stream.rs](../../../../engine/cli/src/events/stream.rs)

```json
{
  "evidence": {
    "engine/cli/README.md": "490b6623f54fba53aad32594311695b6038e3886516eeafa7a990ab941724172",
    "engine/cli/src/events/stream.rs": "bfde349b2bcc6385e09274ff46f96f3c8b6ec78ff00c7d2c82f3ac5f30a1d179"
  },
  "id": "pi-agent-end-size",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "Pi repeats the messages of one attempt on its agent_end line. Import and capture accept up to 8 MiB there. Other lines keep the 2 MiB limit and the whole stream stays bounded at 32 MiB.",
  "title": "Accept longer Pi agent_end lines in JSON streams"
}
```
