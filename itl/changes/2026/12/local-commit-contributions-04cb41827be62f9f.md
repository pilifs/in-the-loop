# Open the client attempts linked to a commit

Applications can read invocation and whole-session assertions and withdrawals at one journal head. The factory commit filter follows only explicit invocation links through the client, checked plans and job results.

- [sessions.rs](../../../../engine/cli/src/sessions.rs)
- [adoption.rs](../../../../engine/cli/tests/adoption.rs)
- [itl_events.py](../../../../engine/python/itl_events.py)
- [factory_events.py](../../../../llm-dlc/tools/factory_events.py)
- [test_factory_events.py](../../../../llm-dlc/tools/test_factory_events.py)

```json
{
  "brief": "getintheloop-events-north-star",
  "evidence": {
    "engine/cli/src/sessions.rs": "4c3c4dc60a145166c96f13d316cc98d8818499883ae1d17a6eda83e3cc2ebbe7",
    "engine/cli/tests/adoption.rs": "875a139443f8eb31f65851b3ed3a5236b2df885c7ffb5dfc04af2afe3db33e6d",
    "engine/python/itl_events.py": "e7be3beccf4955ab9fdfed644d5ffc096e7853cabffbacd65e4be69c8e7d58c0",
    "llm-dlc/tools/factory_events.py": "e19e36aae3b0cfdac1a3cf2d36feca33379209bdc626edcf63392c7112e0a703",
    "llm-dlc/tools/test_factory_events.py": "eb276c23dc38db897f25b10b60a45495030181e53a21eeaa1f2acab95279d9bc"
  },
  "id": "local-commit-contributions",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "Applications can read invocation and whole-session assertions and withdrawals at one journal head. The factory commit filter follows only explicit invocation links through the client, checked plans and job results.",
  "title": "Open the client attempts linked to a commit"
}
```
