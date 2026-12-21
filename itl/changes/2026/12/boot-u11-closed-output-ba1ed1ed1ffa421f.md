# Distinguish closed plan output from a validation rejection

A closed text stream raises ValueError after a plan check or revision has already completed. Record command failure once a result exists, retaining the plan action and independent receipt diagnostic. Earlier validation failures remain rejections.

- [project_plan.py](../../../../llm-dlc/tools/project_plan.py)
- [test_plan_attempts.py](../../../../llm-dlc/tools/test_plan_attempts.py)

```json
{
  "evidence": {
    "llm-dlc/tools/project_plan.py": "684ee876c1acb4e44570c2ffff30610c09d40b69dd038eb1740dfdc808096654",
    "llm-dlc/tools/test_plan_attempts.py": "201e3637670c5a4b38aba53497cf12025204ca607ed3fda3b6b3f8db56c05d30"
  },
  "id": "boot-u11-closed-output",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "A closed text stream raises ValueError after a plan check or revision has already completed. Record command failure once a result exists, retaining the plan action and independent receipt diagnostic. Earlier validation failures remain rejections.",
  "title": "Distinguish closed plan output from a validation rejection"
}
```
