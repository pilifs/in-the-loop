# Reproduce a reviewed budget change through four fresh JVM observations

The offline reader checks both registered outputs for each claim, separates changed contexts from changed values and verifies the public review against its original digest. Both Hop calls matched on both revisions. The run finished before stall checks began.

- [getintheloop-north-star-results.md](../../../../llm-dlc/loops/getintheloop-north-star-results.md)
- [branch.md](../../../../llm-dlc/tools/loop_review/branch.md)
- [hop-test.loop](../../../../llm-dlc/tools/loop_review/examples/hop-test.loop)
- [jvm_comparison.py](../../../../llm-dlc/tools/loop_review/jvm_comparison.py)

```json
{
  "brief": "getintheloop-north-star",
  "evidence": {
    "llm-dlc/loops/getintheloop-north-star-results.md": "1715f5aa917489b656143016595d3a2edc414a46f6a593bbd94bae083ad40de4",
    "llm-dlc/tools/loop_review/branch.md": "76736eae037d052b6e6d8eea8fb065eed2969c0d06f515abaf16bb1ab7deb39b",
    "llm-dlc/tools/loop_review/examples/hop-test.loop": "803b0e28972e392cf3d4986d50e8f13ccffdc54e3b836bd275e2f3755ae72d81",
    "llm-dlc/tools/loop_review/jvm_comparison.py": "d8e6a090574544d4b38d7e0dd1927fec3f6c82adcc48ba0d3690c17663c1746f"
  },
  "id": "compare-branch-jvm",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "The offline reader checks both registered outputs for each claim, separates changed contexts from changed values and verifies the public review against its original digest. Both Hop calls matched on both revisions. The run finished before stall checks began.",
  "title": "Reproduce a reviewed budget change through four fresh JVM observations"
}
```
