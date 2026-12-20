# Scope selected turn registrations to their Java cases

Ignore an unrelated registration before reading its plan digest when the report already knows its selected cases. Keep registration checks strict within those cases and when checking a job across cases.

- [round_plans.py](../../../../llm-dlc/tools/round_plans.py)
- [test_factory_events.py](../../../../llm-dlc/tools/test_factory_events.py)

```json
{
  "evidence": {
    "llm-dlc/tools/round_plans.py": "3a2943cc4d4ec4f9099ebd3649bec9ee98921fdc642b73de3b5088e2d54de084",
    "llm-dlc/tools/test_factory_events.py": "03322b724a9683bcf38a58688238e21d877d6f412429e794b3892c0421fdcd6d"
  },
  "id": "focused-plan-sources",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "Ignore an unrelated registration before reading its plan digest when the report already knows its selected cases. Keep registration checks strict within those cases and when checking a job across cases.",
  "title": "Scope selected turn registrations to their Java cases"
}
```
