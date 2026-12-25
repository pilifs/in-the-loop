# Import saved OpenCode and Pi JSON streams into ITL

Keep only declared tool metadata, usage, turn outcomes and positions in the shared event store. Reopening a saved history needs neither client.

- [README.md](../../../../engine/cli/README.md)
- [stream.rs](../../../../engine/cli/src/events/stream.rs)
- [adoption.rs](../../../../engine/cli/tests/adoption.rs)

```json
{
  "evidence": {
    "engine/cli/README.md": "2287a83fdb10519ed81250856e9674609e573fa9a1547d48c9f3f32bdeefec1e",
    "engine/cli/src/events/stream.rs": "6e013827a49caaa51b4651d05ae3cbf624826bde6ebae0fc6d5bef02d366d522",
    "engine/cli/tests/adoption.rs": "082148ccd62860e768b88eedeb31b9d83cdb9c1db0d9dd947561ef0d2f2a20cb"
  },
  "id": "offline-stream-import",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "Keep only declared tool metadata, usage, turn outcomes and positions in the shared event store. Reopening a saved history needs neither client.",
  "title": "Import saved OpenCode and Pi JSON streams into ITL"
}
```
