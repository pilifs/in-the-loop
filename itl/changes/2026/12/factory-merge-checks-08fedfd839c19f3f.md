# Include both sides of a clean merge in factory change checks

A clean merge in a disposable repository had no local edits, so the factory command said nothing had changed. The test runner identified the two files that the parents brought together. Its path selection now drives the command, including test files moved away by a rename. The post-commit report still lists only uncommitted paths.

- [changes.py](../../../../factory/commands/changes.py)
- [test_commands.py](../../../../factory/test_commands.py)

```json
{
  "evidence": {
    "factory/commands/changes.py": "fdc2d0d20065221ad936fcce176110891a32a5852324fd5fe586bce82dd12673",
    "factory/test_commands.py": "f790dc5334f97b98910db07d28ea914b91718cafb16a65f6a831be203727ecb4"
  },
  "id": "factory-merge-checks",
  "kind": "regression",
  "schema": "itl-change/v1",
  "scope": "A clean merge in a disposable repository had no local edits, so the factory command said nothing had changed. The test runner identified the two files that the parents brought together. Its path selection now drives the command, including test files moved away by a rename. The post-commit report still lists only uncommitted paths.",
  "title": "Include both sides of a clean merge in factory change checks"
}
```
