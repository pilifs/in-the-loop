# Bind each dark decision to the landing that supplied its files

Check the submitted attempt, submission and landed commit against the Git descriptor before applying the rules. A second landing for one descriptor stops comparison before it can overwrite an earlier answer.

- [dark_run.py](../../../../factory/services/dark_run.py)
- [test_dark_run.py](../../../../factory/test_dark_run.py)

```json
{
  "evidence": {
    "factory/services/dark_run.py": "9cd958e50554870c2d9fa8092b0bc5770ff6da209c275dab305df5e76cdf4fdf",
    "factory/test_dark_run.py": "7a794d91fe0154603342b8db76df93c9cbb65f5c66b5d2c0651e4064a828844d"
  },
  "id": "dark-run-descriptor",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "Check the submitted attempt, submission and landed commit against the Git descriptor before applying the rules. A second landing for one descriptor stops comparison before it can overwrite an earlier answer.",
  "title": "Bind each dark decision to the landing that supplied its files"
}
```
