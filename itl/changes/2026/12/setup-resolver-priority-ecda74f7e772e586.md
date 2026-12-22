# Keep retired requests from promoting a paused setup resolver

The runner computes resolver priority before it validates jobs. Exclude retired assembly consumers and malformed owner labels. An ordinary foreground job can still promote the same resolver.

- [pipeline.py](../../../../jobs/pipeline.py)
- [test_setup_permits.py](../../../../jobs/test_setup_permits.py)
- [capacity_versions.py](../../../../llm-dlc/tools/loop_review/capacity_versions.py)

```json
{
  "evidence": {
    "jobs/pipeline.py": "d079a9983a13257c64ff9695e9e0c99d71be4a09dc3778ddcd3cb6801303fb39",
    "jobs/test_setup_permits.py": "e4041acdd01e4a63ed727d004b55032f9413cceac82047866f70f59b5974790e",
    "llm-dlc/tools/loop_review/capacity_versions.py": "94014866134b62aad5cfe2798712c4857072582f09e47dc7cb1b82374e360199"
  },
  "id": "setup-resolver-priority",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "The runner computes resolver priority before it validates jobs. Exclude retired assembly consumers and malformed owner labels. An ordinary foreground job can still promote the same resolver.",
  "title": "Keep retired requests from promoting a paused setup resolver"
}
```
