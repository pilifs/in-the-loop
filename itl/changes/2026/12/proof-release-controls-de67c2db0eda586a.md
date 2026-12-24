# Require the named control for a release comparison

The claim’s control must repeat its result on the merged revision. A matching unrelated control cannot rescue a failed or missing measurement. Release checks also respect holds, avoid duplicate work and preserve unrelated files.

- [finding-confirmation.md](../../../../llm-dlc/finding-confirmation.md)
- [release_check.py](../../../../llm-dlc/tools/release_check.py)
- [test_release_check.py](../../../../llm-dlc/tools/test_release_check.py)

```json
{
  "evidence": {
    "llm-dlc/finding-confirmation.md": "9a9104e3b419f145e762405eebca01384cb5dd199ac169284a27d3df46785ff3",
    "llm-dlc/tools/release_check.py": "ee1724944a9a078085e3d7e9a4a7b16c425df6dcc5e2a6a12d386a9d4527e42f",
    "llm-dlc/tools/test_release_check.py": "b41f96e7b7d74b84ceaff6d8ca823e9109023745243f8508cc7ce8a68756e222"
  },
  "id": "proof-release-controls",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "The claim’s control must repeat its result on the merged revision. A matching unrelated control cannot rescue a failed or missing measurement. Release checks also respect holds, avoid duplicate work and preserve unrelated files.",
  "title": "Require the named control for a release comparison"
}
```
