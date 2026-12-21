# Reproduce a reviewed edit on original jobs and draft its regression patch

Verify the review, rebuild the local program from trusted source, restore job identities and pair the rule with the matching receipt case. Both example patches passed the runner and review tests in disposable copies.

- [getintheloop-north-star-results.md](../../../../llm-dlc/loops/getintheloop-north-star-results.md)
- [proposal.md](../../../../llm-dlc/tools/loop_review/proposal.md)
- [review_patch.py](../../../../llm-dlc/tools/loop_review/review_patch.py)

```json
{
  "brief": "getintheloop-north-star",
  "evidence": {
    "llm-dlc/loops/getintheloop-north-star-results.md": "f8fcd97e417ed866d10ec88c5240ed82b08ca47438ea3679373e82f401c754e9",
    "llm-dlc/tools/loop_review/proposal.md": "5ed0ec6ec459ee984efb254ee016f1b63975d51cc59a8c1fcfdf81a205e9c674",
    "llm-dlc/tools/loop_review/review_patch.py": "9b0d2196f48d95f7de5acebd3a9c6a706fdc538499b7cabadd75ef59c4aedb6e"
  },
  "id": "return-witnessed-runner-edits",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "Verify the review, rebuild the local program from trusted source, restore job identities and pair the rule with the matching receipt case. Both example patches passed the runner and review tests in disposable copies.",
  "title": "Reproduce a reviewed edit on original jobs and draft its regression patch"
}
```
