# Create private progress files safely and clean up failed writes

Create progress temporaries exclusively at mode 0600. Clean up only the current operation’s staging file after ordinary write, sync or replacement errors. Preserve existing files and payload durability.

- [payload.rs](../../../../engine/local/src/payload.rs)
- [test_factory_events.py](../../../../llm-dlc/tools/test_factory_events.py)
- [writer_events.py](../../../../llm-dlc/tools/writer_events.py)

```json
{
  "evidence": {
    "engine/local/src/payload.rs": "9d280e46a2cd958d3bc71f1c8be2ed7a54687a8dc5c5f9d280c404925bde227f",
    "llm-dlc/tools/test_factory_events.py": "bd74ee830bbc8c1ae2a01579581eb42286d7e2d382a046c34c1adff45edec459",
    "llm-dlc/tools/writer_events.py": "cec884dd67331e8f70b99245cfd507832f6b81240c34ee6dd09cd7fcadf42f66"
  },
  "id": "private-event-files",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "Create progress temporaries exclusively at mode 0600. Clean up only the current operation’s staging file after ordinary write, sync or replacement errors. Preserve existing files and payload durability.",
  "title": "Create private progress files safely and clean up failed writes"
}
```
