# Explain what agents did under different clients

Versioned events say which attempt ran, which tools ended and how, what it used and cost, and what nobody saw. A reader that needs Python alone explains them for any client, counts a conversation once after a resume and never gives an unknown number as zero. A decoder makes the events from kept streams of Codex and Antigravity. Nothing live records them yet.

- [main.rs](../../../../engine/cli/src/main.rs)
- [adoption.rs](../../../../engine/cli/tests/adoption.rs)
- [itl_turns.py](../../../../engine/python/itl_turns.py)
- [test_turns.py](../../../../engine/python/test_turns.py)
- [turn_events.py](../../../../factory/clients/turn_events.py)
- [test_turn_events.py](../../../../factory/test_turn_events.py)

```json
{
  "evidence": {
    "engine/cli/src/main.rs": "949b45775e4344f550608c6cb856adbc6690c9ca444c45ba6a1934f856ab3b75",
    "engine/cli/tests/adoption.rs": "cc02c2022325d52a112f8f5c5f4c69e616242edc6940c22e0ebadba0b1ea9873",
    "engine/python/itl_turns.py": "1441e137a7ef3648c23ff0f34c5f30f4deeaa1604ceb49ff1c5700c255b7cb8b",
    "engine/python/test_turns.py": "2795203988a4269ed0d5bbe4e0536ac6550d8ba341c6a2a25ff3bdc8a1f132ac",
    "factory/clients/turn_events.py": "bd42411731b36535ecdd96916c18cecf16c5b5adea939032c3eaab6ad254b74c",
    "factory/test_turn_events.py": "d415e6a74cbe2777e742ec3fe84cda3dae27a9d83e714dec2cb486581addfa4b"
  },
  "id": "agent-turn-events",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "Versioned events say which attempt ran, which tools ended and how, what it used and cost, and what nobody saw. A reader that needs Python alone explains them for any client, counts a conversation once after a resume and never gives an unknown number as zero. A decoder makes the events from kept streams of Codex and Antigravity. Nothing live records them yet.",
  "title": "Explain what agents did under different clients"
}
```
