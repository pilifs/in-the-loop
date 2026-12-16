# Turn a witnessed publisher rule into a tested patch

The checkout verifies a rule and the PR assessments it changes against the original control review. Generated patches carry the expected reopenings and preserve the original factory policy until applied.

- [getintheloop-north-star-results.md](../../../../llm-dlc/loops/getintheloop-north-star-results.md)
- [control_patch.py](../../../../llm-dlc/tools/loop_review/control_patch.py)
- [controls.md](../../../../llm-dlc/tools/loop_review/controls.md)
- [test_publisher_history.py](../../../../llm-dlc/tools/test_publisher_history.py)

```json
{
  "brief": "getintheloop-north-star",
  "evidence": {
    "llm-dlc/loops/getintheloop-north-star-results.md": "bd64ef784a7ad07323baafa01149af320196eec3cdb80f61248a461088ea5a1f",
    "llm-dlc/tools/loop_review/control_patch.py": "447d39f6643446e8046feb635a7ae8b62917774c8d8603bbc743547bf05a4e5a",
    "llm-dlc/tools/loop_review/controls.md": "f83026a6c818cde2a46f7349792b9fa09436e27c898bffe51f30064830d02ce4",
    "llm-dlc/tools/test_publisher_history.py": "2c97398c332df8c3c037b9cd07d2c4f2ddae8bf0a0425ee1ab61e9a4f3bf2c1c"
  },
  "id": "publisher-regression",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "The checkout verifies a rule and the PR assessments it changes against the original control review. Generated patches carry the expected reopenings and preserve the original factory policy until applied.",
  "title": "Turn a witnessed publisher rule into a tested patch"
}
```
