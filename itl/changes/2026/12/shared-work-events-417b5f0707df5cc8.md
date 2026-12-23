# Let shared events hold only declared facts

The shared journal refuses an event of an undeclared kind or with an undeclared fact, and no type takes free text. Every event says who did it and what it is based on, and when it happened if its source knows. Kinds are declared in files that are reviewed like code, and the journal keeps a copy of each version. The writer's whole history loads with these rules, and its landing records can be made again from the events.

- [kinds.rs](../../../../engine/cli/src/work/kinds.rs)
- [check_work.py](../../../../engine/python/check_work.py)
- [ledger_kinds.toml](../../../../engine/work/ledger_kinds.toml)
- [ledger_load.py](../../../../engine/work/ledger_load.py)
- [facts.rs](../../../../engine/work/src/facts.rs)
- [model.rs](../../../../engine/work/src/model.rs)
- [rules.rs](../../../../engine/work/src/rules.rs)
- [rules.rs](../../../../engine/work/tests/rules.rs)

```json
{
  "evidence": {
    "engine/cli/src/work/kinds.rs": "0fdd825d34d2868f33f61472ca2036c3baae3874c0ff880eaa7acf19e37c97f0",
    "engine/python/check_work.py": "8a88cdf3ca5af59de0641b1ffb76439f3fae6e18b2c146d504becbc47946349b",
    "engine/work/ledger_kinds.toml": "2a0440f6cb4c6294fe45723bab8b77c71bc2da517bcd047a10dcd73969718e03",
    "engine/work/ledger_load.py": "4492d249247d278fe60a809af53420120f9ac508f5a35cda5f35d29175f7a4df",
    "engine/work/src/facts.rs": "4e6964418a61ac20546cdcd3087f7e1ddf556e4763076eae4d8dd2671b64f4f8",
    "engine/work/src/model.rs": "7e44e7e5743921d808e12eb35de1473cea1b0c364814f6199ade7fea536751c7",
    "engine/work/src/rules.rs": "4ee014b0b3105642013b9a832788ca8b673f8344908ab2d3299d8e3b0190359b",
    "engine/work/tests/rules.rs": "0e1aa0de9baf361042e4fae1114c82d2d9ffbe740949c8f40c4a4bcc136da211"
  },
  "id": "shared-work-events",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "The shared journal refuses an event of an undeclared kind or with an undeclared fact, and no type takes free text. Every event says who did it and what it is based on, and when it happened if its source knows. Kinds are declared in files that are reviewed like code, and the journal keeps a copy of each version. The writer's whole history loads with these rules, and its landing records can be made again from the events.",
  "title": "Let shared events hold only declared facts"
}
```
