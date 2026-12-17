# Check affected outputs separately from the edit that reached them

The CLI can compare several observed files on the same branch. A match further down the graph can restore a file reader while the original review remains open.

- [README.md](../../../../engine/cli/README.md)
- [impact.rs](../../../../engine/cli/src/impact.rs)
- [adoption.rs](../../../../engine/cli/tests/adoption.rs)
- [getintheloop-causal-graph-north-star-results.md](../../../../llm-dlc/loops/getintheloop-causal-graph-north-star-results.md)

```json
{
  "brief": "getintheloop-causal-graph-north-star",
  "evidence": {
    "engine/cli/README.md": "5b3e63d162561c430d17465912b1fe0ef3d209eac3768b6282b242bcefcdd836",
    "engine/cli/src/impact.rs": "a6f751788a8f7dd94e7bb3c0f832fe5918dd129c97abb8caaf99b865b5f32d0f",
    "engine/cli/tests/adoption.rs": "8551fbfd50ceb5d2f892e603604f1810b4d104fe6d17dbef0d5f3123c37ab852",
    "llm-dlc/loops/getintheloop-causal-graph-north-star-results.md": "fc9d3f884f25788a8f0c5505a478aee8ce3446931242c62e2294e3a80830c801"
  },
  "id": "match-downstream-outputs",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "The CLI can compare several observed files on the same branch. A match further down the graph can restore a file reader while the original review remains open.",
  "title": "Check affected outputs separately from the edit that reached them"
}
```
