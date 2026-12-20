# Attach a trial to a branch without building the branch again

History._trial in engine/python/itl.py built the parent history a second time to compare pins. On a branch of an earlier trial that build used the branch's own stored projection and claims, so the pins were equal by construction; it is removed, and the contract check_queries.py now asserts the invariant. A history read from a journal is checked as before. Same pins, exports, evidence and refusals on three generated journals; a trial on a branch takes 23 to 34% less.

- [check_queries.py](../../../../engine/python/check_queries.py)
- [itl.py](../../../../engine/python/itl.py)
- [events-review-refactor-results.md](../../../../llm-dlc/loops/events-review-refactor-results.md)

```json
{
  "evidence": {
    "engine/python/check_queries.py": "d8f8b28372ee3d1eff18d5b9e6b093aee53c3243f66fdde1b882122f757c8791",
    "engine/python/itl.py": "00dea5fda3564d8511503f8876c7e72b6d0c9247a93e590120f2c3ce0c4f1220",
    "llm-dlc/loops/events-review-refactor-results.md": "2142120b03e0c497abf1406051ad7618e07bf8c3f704371688ecd1d6d2dc37f4"
  },
  "id": "client-trial-on-branch",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "History._trial in engine/python/itl.py built the parent history a second time to compare pins. On a branch of an earlier trial that build used the branch's own stored projection and claims, so the pins were equal by construction; it is removed, and the contract check_queries.py now asserts the invariant. A history read from a journal is checked as before. Same pins, exports, evidence and refusals on three generated journals; a trial on a branch takes 23 to 34% less.",
  "title": "Attach a trial to a branch without building the branch again"
}
```
