# Follow Claude Code turns through the local factory

Each recorded cycle or summary connects its context to job requests. The loop confirms a session against the exact observed stream and reuses the same tool results in the session and factory views.

- [claude_events.py](../../../../llm-dlc/tools/claude_events.py)
- [client_events.py](../../../../llm-dlc/tools/client_events.py)
- [event_demo.py](../../../../llm-dlc/tools/event_demo.py)
- [feature-loop.sh](../../../../llm-dlc/tools/feature-loop.sh)
- [test_factory_events.py](../../../../llm-dlc/tools/test_factory_events.py)

```json
{
  "brief": "getintheloop-events-north-star",
  "evidence": {
    "llm-dlc/tools/claude_events.py": "fa9fad859ca817e3e1a3e1729fa931c33a26a7db97752b4d7f7753737ffa440f",
    "llm-dlc/tools/client_events.py": "cfa4d6251092552d7ee03cf900dccaed72b0dde9d8090b98b82a7570191ba678",
    "llm-dlc/tools/event_demo.py": "2dc92297d468a0069aec955709ed28af6f3fd6140d6d04f26319fdc4f1347ca2",
    "llm-dlc/tools/feature-loop.sh": "179d0cac4ff5d6bbfe416fa95996c662c0346664126b6c663a4e45086bf1a29e",
    "llm-dlc/tools/test_factory_events.py": "16248d3a0b0363a165c3743045dd7d1537f35763c2506b6ca944fc97f0bff37b"
  },
  "id": "factory-claude-turns",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "Each recorded cycle or summary connects its context to job requests. The loop confirms a session against the exact observed stream and reuses the same tool results in the session and factory views.",
  "title": "Follow Claude Code turns through the local factory"
}
```
