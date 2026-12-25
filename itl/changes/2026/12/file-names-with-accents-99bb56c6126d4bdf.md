# A file with a letter such as é in its name can be committed

The commit writer refused such a file in any commit, because it wrote the name in a form that jj doesn't read. Names in plain ASCII are passed on as before.

- [writer_commit.py](../../../../factory/landing/writer_commit.py)
- [test_writer_merges.py](../../../../llm-dlc/tools/test_writer_merges.py)

```json
{
  "evidence": {
    "factory/landing/writer_commit.py": "e4e26571c2452fd1c6bb3a96e1c59fc2f128aabbf5de4c7f72bfbc355b7cde69",
    "llm-dlc/tools/test_writer_merges.py": "5351648c151a0e357580ffe47c8bef120ea49e0f42459bdcb2f34a081be495aa"
  },
  "id": "file-names-with-accents",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "The commit writer refused such a file in any commit, because it wrote the name in a form that jj doesn't read. Names in plain ASCII are passed on as before.",
  "title": "A file with a letter such as é in its name can be committed"
}
```
