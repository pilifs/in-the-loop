# Keep landing and session links tied to their evidence

A landing follows only local input references, even when another journal uses the same event ID. Follow-up commands distinguish agent conversations, recorded runs and actual tool starts. A conversation takes precedence over a command alone. The session report marks matches without a client as uncertain, and only full Git object IDs lead to itl why.

- [hooks.rs](../../../../engine/cli/src/events/hooks.rs)
- [shared.rs](../../../../engine/cli/src/shared.rs)
- [agents.rs](../../../../engine/cli/tests/agents.rs)

```json
{
  "evidence": {
    "engine/cli/src/events/hooks.rs": "c4354941366f715e4ee22df2f86b4557d61a18150fff86f708095b9c69214bd9",
    "engine/cli/src/shared.rs": "8a538418f1e7a41107bf2f9a0fed913e3bf74570f332874b02c7114ccf34a673",
    "engine/cli/tests/agents.rs": "7b2602f6ae72a42d76cbe3810ad9fda58812798df82580ebd779c6080ff77a37"
  },
  "id": "shared-report-attribution",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "A landing follows only local input references, even when another journal uses the same event ID. Follow-up commands distinguish agent conversations, recorded runs and actual tool starts. A conversation takes precedence over a command alone. The session report marks matches without a client as uncertain, and only full Git object IDs lead to itl why.",
  "title": "Keep landing and session links tied to their evidence"
}
```
