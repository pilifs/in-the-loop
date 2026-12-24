# Keep a returned release check out of its case's review

The landing took the folder of a returned release check for new evidence and would have asked for a review of the case. The review and the safety answer would also have waited for a check that names the case as its own. A result that only holds release.json now renews the list and asks for no review, and the check names no case.

- [landings.py](../../../../factory/rules/landings.py)
- [release_check.py](../../../../llm-dlc/tools/release_check.py)
- [test_release_check.py](../../../../llm-dlc/tools/test_release_check.py)
- [Previous change](../../2026/12/proof-release-controls-25eaa86d26c4d201.md)

```json
{
  "evidence": {
    "factory/rules/landings.py": "0a3dc7bca6d27f4d0826d5902c435ed9e0d163e4528b2921a13f88427b97723b",
    "llm-dlc/tools/release_check.py": "b33137db857ec9341708a38eeea869a7d2c19aba1f23ec3bbc5ae1262f0963cf",
    "llm-dlc/tools/test_release_check.py": "f07d38d8667859ee5c4de474797f6260394d40c97adfab04a369d12f8ca8cbaa"
  },
  "id": "proof-release-controls",
  "kind": "correction",
  "previous": "itl/changes/2026/12/proof-release-controls-25eaa86d26c4d201.md",
  "schema": "itl-change/v1",
  "scope": "The landing took the folder of a returned release check for new evidence and would have asked for a review of the case. The review and the safety answer would also have waited for a check that names the case as its own. A result that only holds release.json now renews the list and asks for no review, and the check names no case.",
  "title": "Keep a returned release check out of its case's review"
}
```
