# Keep quoted examples out of the open findings list

The list treated headings and importance lines in fenced examples as real. A sample section could hide the remaining open findings. The list now uses the same fence handling as the guide reader. Both kinds of fence are covered in the regression test.

- [findings.py](../../../../factory/commands/findings.py)
- [test_commands.py](../../../../factory/test_commands.py)

```json
{
  "evidence": {
    "factory/commands/findings.py": "a826724d78bc9d62b77bb560c393f2f2fb972f488e00e4b3690387add676fa35",
    "factory/test_commands.py": "8d8c65cd1c2fee0c57bf5d92dbc5f6da8a8eb3507ee469e69126c60316385435"
  },
  "id": "findings-ignore-examples",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "The list treated headings and importance lines in fenced examples as real. A sample section could hide the remaining open findings. The list now uses the same fence handling as the guide reader. Both kinds of fence are covered in the regression test.",
  "title": "Keep quoted examples out of the open findings list"
}
```
