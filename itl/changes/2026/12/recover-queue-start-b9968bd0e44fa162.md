# Recover an acknowledged setup after the watcher exits

Two watcher polls now reproduce the uninterrupted phase, session and start after a lost queue write or an interrupted journal delivery. Losing the controller acknowledgement leaves the launch unresolved and prevents a second dispatch or reordering.

- [brief_queue.py](../../../../llm-dlc/tools/brief_queue.py)
- [queue_dispatch.py](../../../../llm-dlc/tools/queue_dispatch.py)
- [queue_state.py](../../../../llm-dlc/tools/queue_state.py)
- [README.md](../../../../verification/replay/README.md)
- [interrupted_start.py](../../../../verification/replay/interrupted_start.py)

```json
{
  "brief": "getintheloop-north-star",
  "evidence": {
    "llm-dlc/tools/brief_queue.py": "f8fa8b9f9bdeb98ce9a979a6f9da5625c1f036aee733bc8aa33991084d746835",
    "llm-dlc/tools/queue_dispatch.py": "ff86fe4039f2aa7c3ef670fb03aafe07b6c0a2c43ecc384e9a6466122b72ccae",
    "llm-dlc/tools/queue_state.py": "c7a2ff3f07ec7cb3c639a54dc1e86815d20c5114e7712070abd177fc5a3b0a95",
    "verification/replay/README.md": "23a24a1ec3b8abd6414d2570e3ed9b69666180749f65354d0c2733f293a48e3a",
    "verification/replay/interrupted_start.py": "1b5d5e2eb0a58fe352583e62c748349d8039b2eee81d513e39aa777ace21ed1f"
  },
  "id": "recover-queue-start",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "Two watcher polls now reproduce the uninterrupted phase, session and start after a lost queue write or an interrupted journal delivery. Losing the controller acknowledgement leaves the launch unresolved and prevents a second dispatch or reordering.",
  "title": "Recover an acknowledged setup after the watcher exits"
}
```
