# Distinguish job output payloads from result indexes

Both offline script inventory queries verify and parse index.json files in job output folders. A payload without a results field contributes no rows. Required result indexes and any supplied results list remain subject to validation.

- [README.md](../../../../jobs/README.md)
- [script_inventory.py](../../../../jobs/script_inventory.py)
- [test_script_inventory_commit.py](../../../../jobs/test_script_inventory_commit.py)
- [Previous change](../../2026/12/script-inventory-at-commit-736afca9b6d5a8af.md)

```json
{
  "evidence": {
    "jobs/README.md": "0de07152f0e04c7ab9f5c7ee877884b3d34df208c685b63f189e5be3a1f7a550",
    "jobs/script_inventory.py": "85f1458ccf9c78a02b1946611e9f9ecd8db1cd60da8473cc7fe40567e053a426",
    "jobs/test_script_inventory_commit.py": "f0a01edb7550cccb12fe2b2e7e6252dd51c950945bbfc8042b10bc9047f3c6cd"
  },
  "id": "script-inventory-at-commit",
  "kind": "correction",
  "previous": "itl/changes/2026/12/script-inventory-at-commit-736afca9b6d5a8af.md",
  "schema": "itl-change/v1",
  "scope": "Both offline script inventory queries verify and parse index.json files in job output folders. A payload without a results field contributes no rows. Required result indexes and any supplied results list remain subject to validation.",
  "title": "Distinguish job output payloads from result indexes"
}
```
