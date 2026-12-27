# Show checkpoint decisions between two reviewers or two workers

A fresh collaboration account links a decision to its suggestion and offer when both editors share a team and round. These decisions show consideration only. Later delivery limits remain binding and saved accounts retain their original answers.

- [collaboration.rs](../../../../engine/cli/src/provenance/collaboration.rs)
- [advice.rs](../../../../engine/cli/src/provenance/collaboration/advice.rs)
- [agents.rs](../../../../engine/cli/tests/agents.rs)
- [collaboration.rs](../../../../engine/cli/tests/agents/collaboration.rs)

```json
{
  "evidence": {
    "engine/cli/src/provenance/collaboration.rs": "fea5c61ecf1f50cac659357656ec9c858ac560f46ca602b61cccf30bb9dd713d",
    "engine/cli/src/provenance/collaboration/advice.rs": "e591d8c1b40e9c6db29cce78a860ca7c000893ed9ae2965fcce4fe2cd64881af",
    "engine/cli/tests/agents.rs": "f2eb0436d0680a854ca6246b96de6ece795b4dce58c6edfaf910122e9bc9b4b6",
    "engine/cli/tests/agents/collaboration.rs": "184292e3289f7932f4723cca748814895f43b69bf1ff6fa90133c215516695b3"
  },
  "id": "same-role-checkpoint-decisions",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "A fresh collaboration account links a decision to its suggestion and offer when both editors share a team and round. These decisions show consideration only. Later delivery limits remain binding and saved accounts retain their original answers.",
  "title": "Show checkpoint decisions between two reviewers or two workers"
}
```
