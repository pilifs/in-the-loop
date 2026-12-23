# Keep delayed hooks and losses with the right launch

A delayed tool start or a lost event stays ahead of a finish or resume in the same session. Other sessions can still make progress. Status keeps each client's latest time and loss warning across interleaved sessions, and checks for losses in a single pass. An incomplete agy message can mark a loss but cannot assign a command to a tool call.

- [events.rs](../../../../engine/cli/src/events.rs)
- [hooks.rs](../../../../engine/cli/src/events/hooks.rs)
- [agy.rs](../../../../engine/cli/src/events/hooks/agy.rs)
- [sessions.rs](../../../../engine/cli/src/sessions.rs)
- [agents.rs](../../../../engine/cli/tests/agents.rs)
- [agents.rs](../../../../engine/local/src/agents.rs)

```json
{
  "evidence": {
    "engine/cli/src/events.rs": "4fe6503bff613b62af95bc39027bcf7ef349d52e1b09af8f119d05252e110bc0",
    "engine/cli/src/events/hooks.rs": "4c69f27cb25e0d0ee267329f0c1873c31424e7b8ada31dc1b40df86ab132e5d5",
    "engine/cli/src/events/hooks/agy.rs": "d19ce6bba00283e8811b1f8610dde595c3b34322d349ae4b15fd7125ebb8164f",
    "engine/cli/src/sessions.rs": "0b8a21b6383ebc25abd4c116b51391965bcb2e056c599903a2b7b9a2fd9cc12f",
    "engine/cli/tests/agents.rs": "082973ac4fa2e17f2280618a32201ec72e718bb314198c40fa946721b8e2c091",
    "engine/local/src/agents.rs": "08e4165528fedf311701e919e92d4b56870b9b3a8d35c09506abf39d0797d058"
  },
  "id": "agent-hook-queue-order",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "A delayed tool start or a lost event stays ahead of a finish or resume in the same session. Other sessions can still make progress. Status keeps each client's latest time and loss warning across interleaved sessions, and checks for losses in a single pass. An incomplete agy message can mark a loss but cannot assign a command to a tool call.",
  "title": "Keep delayed hooks and losses with the right launch"
}
```
