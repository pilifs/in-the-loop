# Explain what agents did under different clients

Versioned events say which attempt ran, which tools ended and how, what it used and cost, and what nobody saw. A reader that needs Python alone explains them for any client, counts a conversation once after a resume, never gives an unknown number as zero and calls a sum complete only if every attempt ended and was counted. A decoder makes the events from kept streams of Codex and Antigravity. Nothing live records them yet.

- [main.rs](../../../../engine/cli/src/main.rs)
- [adoption.rs](../../../../engine/cli/tests/adoption.rs)
- [itl_turns.py](../../../../engine/python/itl_turns.py)
- [test_turns.py](../../../../engine/python/test_turns.py)
- [tool_steps.py](../../../../factory/clients/tool_steps.py)
- [turn_events.py](../../../../factory/clients/turn_events.py)
- [test_turn_events.py](../../../../factory/test_turn_events.py)
- [Previous change](../../2027/01/agent-turn-events-290e452b3be978db.md)

```json
{
  "evidence": {
    "engine/cli/src/main.rs": "949b45775e4344f550608c6cb856adbc6690c9ca444c45ba6a1934f856ab3b75",
    "engine/cli/tests/adoption.rs": "cc02c2022325d52a112f8f5c5f4c69e616242edc6940c22e0ebadba0b1ea9873",
    "engine/python/itl_turns.py": "24acc2f871e85dfa2b8d2523ad563dfd4d9d21fe083f3b6ec0f5569aec16b4bd",
    "engine/python/test_turns.py": "1906fa69bb6dae3e4f5a061c9af77975ac913bff8172a2b6166fb88f6e21d6fe",
    "factory/clients/tool_steps.py": "468bdddf39b837d525009694a91472f151b64021d12a52ef18b73951bae1e3e6",
    "factory/clients/turn_events.py": "5b89f9817e8b4fc345ac4264a0497e596a40ef20b0dd9ca3912506214f6a0cfd",
    "factory/test_turn_events.py": "19bb6cd381e6c8c03f99f1bb82b3d3c9dc9bf1a8de931c380494ec10ec3f58ab"
  },
  "id": "agent-turn-events",
  "kind": "capability",
  "previous": "itl/changes/2027/01/agent-turn-events-290e452b3be978db.md",
  "schema": "itl-change/v1",
  "scope": "Versioned events say which attempt ran, which tools ended and how, what it used and cost, and what nobody saw. A reader that needs Python alone explains them for any client, counts a conversation once after a resume, never gives an unknown number as zero and calls a sum complete only if every attempt ended and was counted. A decoder makes the events from kept streams of Codex and Antigravity. Nothing live records them yet.",
  "title": "Explain what agents did under different clients"
}
```
