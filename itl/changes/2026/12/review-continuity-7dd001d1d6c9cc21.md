# Keep unrelated writes out of the handoff observation

The worker checks the recorded round and current bindings after its one status write. A moving unrelated journal item cannot displace the reviewer. A replaced owner or changed report still needs verification.

- [pairs.py](../../../../factory/commands/pairs.py)
- [pair_review.py](../../../../factory/services/pair_review.py)
- [test_review_continuity.py](../../../../factory/test_review_continuity.py)
- [review-continuity-results.md](../../../../llm-dlc/loops/review-continuity-results.md)
- [Previous change](../../2026/12/review-continuity-30a82861dda2c759.md)

```json
{
  "evidence": {
    "factory/commands/pairs.py": "fa888cca5d5ab763a3c3fdfb311a8eaf0d3d57f2a65a16d2683b54c67b08ec22",
    "factory/services/pair_review.py": "891f97929ef3048407866d4046c33ea4e0528a387f4e51ea174b21beb01e12e6",
    "factory/test_review_continuity.py": "469b96c32e129ca98ff2ed0cdb9ec916e8d4992d305c273501c7b672ecb7f98a",
    "llm-dlc/loops/review-continuity-results.md": "3f2d4b3d149c9d50a20e926e7a40ec3bbede35db4a3460d17a8a365e75dacbb1"
  },
  "id": "review-continuity",
  "kind": "correction",
  "previous": "itl/changes/2026/12/review-continuity-30a82861dda2c759.md",
  "schema": "itl-change/v1",
  "scope": "The worker checks the recorded round and current bindings after its one status write. A moving unrelated journal item cannot displace the reviewer. A replaced owner or changed report still needs verification.",
  "title": "Keep unrelated writes out of the handoff observation"
}
```
