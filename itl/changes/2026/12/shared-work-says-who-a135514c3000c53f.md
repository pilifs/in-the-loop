# Say who asks with ITL_HOOKS=off

With this switch itl names nobody by itself in a shared journal and refuses a request that does not say who asks. An agent gives --by agent, and itl still finds its client and session ID. The job runner has the switch because it works for everybody, but an agent can have started it. Without the rule its jobs could get that agent's name for good.

- [hooks.rs](../../../../engine/cli/src/events/hooks.rs)
- [work.rs](../../../../engine/cli/src/work.rs)
- [check_work.py](../../../../engine/python/check_work.py)
- [itl_work.py](../../../../engine/python/itl_work.py)
- [README.md](../../../../engine/work/README.md)

```json
{
  "evidence": {
    "engine/cli/src/events/hooks.rs": "61170c0c2f9356b0fe3d2eddaaf19cf16ae4ad5017f918db66a5832927471cc7",
    "engine/cli/src/work.rs": "4b67f99c27bd9490efaf69943ba724510eff78232611cd0f1713c6540f14ebc3",
    "engine/python/check_work.py": "180026b6cd49d926e848d3154673171ef976141fc16df9af267f11d7e07ce2ef",
    "engine/python/itl_work.py": "a99ab16999f9a84f16619a748afe35cf4713cd80235c62713bf51cfd5aaafdb1",
    "engine/work/README.md": "bc3a45d607520dddba198ea3bd0c6a12c26f6530c745a5a97535f755b6d56a71"
  },
  "id": "shared-work-says-who",
  "kind": "decision",
  "schema": "itl-change/v1",
  "scope": "With this switch itl names nobody by itself in a shared journal and refuses a request that does not say who asks. An agent gives --by agent, and itl still finds its client and session ID. The job runner has the switch because it works for everybody, but an agent can have started it. Without the rule its jobs could get that agent's name for good.",
  "title": "Say who asks with ITL_HOOKS=off"
}
```
