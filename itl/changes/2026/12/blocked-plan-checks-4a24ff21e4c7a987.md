# Distinguish a registered obstacle from a check that stopped there

A plan with questions can stop before runtime and control validation. Record its blocker digest on import and cite it when a live plan check stops. The claim, turn and controller reports show the affected registration. If a wrapper belongs to a different worktree, retain the local registration without attributing the action.

- [claim_events.py](../../../../llm-dlc/tools/claim_events.py)
- [client_events.py](../../../../llm-dlc/tools/client_events.py)
- [factory_events.py](../../../../llm-dlc/tools/factory_events.py)
- [project_plan.py](../../../../llm-dlc/tools/project_plan.py)
- [test_project_plan.py](../../../../llm-dlc/tools/test_project_plan.py)

```json
{
  "brief": "getintheloop-events-north-star",
  "evidence": {
    "llm-dlc/tools/claim_events.py": "050fbba3e4f71ab9638f87e499e1a4d60d543b3f63a8e9382767d36a47f326c6",
    "llm-dlc/tools/client_events.py": "b2cfd3e82460f983b7d8191c23f0d00735525a0970646066f293b5d9c00f8aad",
    "llm-dlc/tools/factory_events.py": "066a845deb1c4b9faece1ed6f8fe46d2eb074f936839fbd4ab5cace991a1da08",
    "llm-dlc/tools/project_plan.py": "2dfd54928c8742260b78310e93e41127927db14c1632284123158092d5124962",
    "llm-dlc/tools/test_project_plan.py": "f822b5cabe57cd5a76d926b7120128c1dcd96321f844ce084933516a9e96718a"
  },
  "id": "blocked-plan-checks",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "A plan with questions can stop before runtime and control validation. Record its blocker digest on import and cite it when a live plan check stops. The claim, turn and controller reports show the affected registration. If a wrapper belongs to a different worktree, retain the local registration without attributing the action.",
  "title": "Distinguish a registered obstacle from a check that stopped there"
}
```
