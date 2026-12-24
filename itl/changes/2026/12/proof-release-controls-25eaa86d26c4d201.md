# Release temporary downloads after each check

Use one HTTP opener for a check. Close missing-file responses and release the temporary copies of published files on success and failure. A retry requests its own metadata and final confirmation, while the selected JARs remain available to the program.

- [release_check.py](../../../../llm-dlc/tools/release_check.py)
- [test_release_check.py](../../../../llm-dlc/tools/test_release_check.py)
- [Previous change](../../2026/12/proof-release-controls-4722a70b1f242dea.md)

```json
{
  "evidence": {
    "llm-dlc/tools/release_check.py": "0b8f6d9179081143f66ae0cb81dbd0d58e7d192e91d3944c76d81de660f1c54e",
    "llm-dlc/tools/test_release_check.py": "ccfbec76d89192bf9d506c64d9950a1359d792f8666c1a534e95cc21eaf4785c"
  },
  "id": "proof-release-controls",
  "kind": "correction",
  "previous": "itl/changes/2026/12/proof-release-controls-4722a70b1f242dea.md",
  "schema": "itl-change/v1",
  "scope": "Use one HTTP opener for a check. Close missing-file responses and release the temporary copies of published files on success and failure. A retry requests its own metadata and final confirmation, while the selected JARs remain available to the program.",
  "title": "Release temporary downloads after each check"
}
```
