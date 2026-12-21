# Keep an unqualified checker answer open in a PR review

A raw checker result could reach the PR summary even when qualification failed. A vacuous proof or unconfirmed replay now leaves the review side open with its blocker and the raw checker answer preserved separately. A downstream reassessment reads the same conclusion.

- [project-proof.md](../../../../llm-dlc/project-proof.md)
- [project_review.py](../../../../llm-dlc/tools/project_review.py)
- [test_project_pr.py](../../../../llm-dlc/tools/test_project_pr.py)

```json
{
  "brief": "itl-documentation-north-star",
  "evidence": {
    "llm-dlc/project-proof.md": "7cfcb3f24a01d06a33987a2ef2b7658a28b585b183c0861e88550bbcedf39301",
    "llm-dlc/tools/project_review.py": "c95df7db334d37f614b52afb2a253d90e359c1416d32025002192cd472fb9915",
    "llm-dlc/tools/test_project_pr.py": "b7f118a537a3ae4f95446e5209ef60a6cc511ff434dcc97bad9aa02effecc2cb"
  },
  "id": "open-checker-side",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "A raw checker result could reach the PR summary even when qualification failed. A vacuous proof or unconfirmed replay now leaves the review side open with its blocker and the raw checker answer preserved separately. A downstream reassessment reads the same conclusion.",
  "title": "Keep an unqualified checker answer open in a PR review"
}
```
