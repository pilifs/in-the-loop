# Find all detected callers of a verification script at one commit

An offline lookup lists job references, tests, code, pages and historical records beyond the published samples. It uses the current inventory classifier on pinned Git objects and distinguishes missing scripts and unreadable inputs from an empty result.

- [README.md](../../../../jobs/README.md)
- [script_inventory.py](../../../../jobs/script_inventory.py)
- [test_script_inventory.py](../../../../jobs/test_script_inventory.py)
- [README.md](../../../../verification/README.md)

```json
{
  "evidence": {
    "jobs/README.md": "22e6027fd1630fad69fb962e64bcda113eeed93f37cd35e4a9bd0e09b9929a16",
    "jobs/script_inventory.py": "b4123e35897d27bcda8b60b03849fdcf8b9ffa44ce7ab9b8d7e2cb712b97d1cd",
    "jobs/test_script_inventory.py": "df8976e5fff389bec7af5d41b95da77f078f5b051cedefc992ad859417effba7",
    "verification/README.md": "66bb7d62c227f529e9ea1d6fdd0d959793b949ffc8ea6a761ec2cbb3e653dc23"
  },
  "id": "script-callers-at-commit",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "An offline lookup lists job references, tests, code, pages and historical records beyond the published samples. It uses the current inventory classifier on pinned Git objects and distinguishes missing scripts and unreadable inputs from an empty result.",
  "title": "Find all detected callers of a verification script at one commit"
}
```
