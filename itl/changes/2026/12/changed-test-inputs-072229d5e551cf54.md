# Keep changed-test selection accurate across edits and renames

Scope path lookups to one selection and verify persisted parser facts before trusting them. Include both sides of a jj rename, direct path loaders and package tests after deletions. Retain the shared guide lookup for large documentation changes.

- [test_changed_selection.py](../../../../lib/tools/test_changed_selection.py)
- [test_costs.py](../../../../lib/tools/test_costs.py)
- [test_test_costs.py](../../../../lib/tools/test_test_costs.py)

```json
{
  "evidence": {
    "lib/tools/test_changed_selection.py": "1970233d8d7f87abd95532f122eb6248450cdbc30d10d0e282d0c76b40c2c687",
    "lib/tools/test_costs.py": "fa4a03cd7232519e68f04bed1375b92c34106bd81586b0b75eba5aed3f8db78c",
    "lib/tools/test_test_costs.py": "69117409ccad7812b9fac321b8ae137f39d9966b142c4a8c1aa600ebcf6e8ad1"
  },
  "id": "changed-test-inputs",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "Scope path lookups to one selection and verify persisted parser facts before trusting them. Include both sides of a jj rename, direct path loaders and package tests after deletions. Retain the shared guide lookup for large documentation changes.",
  "title": "Keep changed-test selection accurate across edits and renames"
}
```
