# Explain what agents did under different clients

Versioned events say which attempt ran, which tools ended and how, what it used and cost, and what nobody saw. A reader that needs Python alone explains them for any client, counts a conversation once after a resume, never gives an unknown number as zero and calls a sum complete only after a confirmed end. A decoder makes the events from kept streams of Codex and Antigravity. Nothing live records them yet.

- [main.rs](../../../../engine/cli/src/main.rs)
- [adoption.rs](../../../../engine/cli/tests/adoption.rs)
- [itl_turns.py](../../../../engine/python/itl_turns.py)
- [test_turns.py](../../../../engine/python/test_turns.py)
- [turn_events.py](../../../../factory/clients/turn_events.py)
- [test_turn_events.py](../../../../factory/test_turn_events.py)
- [Previous change](../../2027/01/agent-turn-events-280c5d4ecafe976b.md)

```json
{
  "evidence": {
    "engine/cli/src/main.rs": "949b45775e4344f550608c6cb856adbc6690c9ca444c45ba6a1934f856ab3b75",
    "engine/cli/tests/adoption.rs": "cc02c2022325d52a112f8f5c5f4c69e616242edc6940c22e0ebadba0b1ea9873",
    "engine/python/itl_turns.py": "65cdd4ac320ad0391c539e1544600571a343b4958ae0bcf85cdb1d7b2053e51c",
    "engine/python/test_turns.py": "c2d77fd11de0bb7e9deddfe0292c34ac22343747f52e4300fc1a356a2f4f1f3a",
    "factory/clients/turn_events.py": "ac7be3a4a3ddd96f7cb1468920d997f0b75202bf7d148349c6e89a3b62f11617",
    "factory/test_turn_events.py": "03840870f01f00f58df6f26f7d92a8307c128e2a6fcf42ddc10cbd3c6baeb9fc"
  },
  "id": "agent-turn-events",
  "kind": "capability",
  "previous": "itl/changes/2027/01/agent-turn-events-280c5d4ecafe976b.md",
  "schema": "itl-change/v1",
  "scope": "Versioned events say which attempt ran, which tools ended and how, what it used and cost, and what nobody saw. A reader that needs Python alone explains them for any client, counts a conversation once after a resume, never gives an unknown number as zero and calls a sum complete only after a confirmed end. A decoder makes the events from kept streams of Codex and Antigravity. Nothing live records them yet.",
  "title": "Explain what agents did under different clients"
}
```
