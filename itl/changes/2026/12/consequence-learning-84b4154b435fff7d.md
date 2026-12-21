# Reuse an observed experiment across proposals and check it offline

The client checks both comparisons and commits to the expected history, intervention, alternative, restored support and remaining unknowns. Changing the forecast or substituting a different experiment invalidates the finding.

- [adoption.rs](../../../../engine/cli/tests/adoption.rs)
- [check_queries.py](../../../../engine/python/check_queries.py)
- [itl.py](../../../../engine/python/itl.py)

```json
{
  "brief": "getintheloop-causal-graph-north-star",
  "evidence": {
    "engine/cli/tests/adoption.rs": "b04f4a7af098cc6ef14b912e30aa1bb72a9792462cb6c4213b93022f5b90ba4c",
    "engine/python/check_queries.py": "86f15118c1d9d64151a5e8b0ff662d44edd956285fc1f177171369d433a8709e",
    "engine/python/itl.py": "4766f807239bb99b65e731dcf69ab9a2b2ef90f2b3f16a331516e2d3131e2f41"
  },
  "id": "consequence-learning",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "The client checks both comparisons and commits to the expected history, intervention, alternative, restored support and remaining unknowns. Changing the forecast or substituting a different experiment invalidates the finding.",
  "title": "Reuse an observed experiment across proposals and check it offline"
}
```
