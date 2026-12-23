# Check scoped commit sizes without reading unrelated content

Git 2.53.0 read roughly 16 MiB to identify changes to one file in a 512-file test with stale index times. Listing selected tracked and untracked paths first cut that to roughly 7 KiB. The writer checks their sizes and asks Git which files changed if any could exceed the limit. The decisions matched the earlier check for all 94 tested selections, including a large unchanged file and a directory with a non-UTF-8 name.

- [test_writer_cutover.py](../../../../llm-dlc/tools/test_writer_cutover.py)
- [writer_commit.py](../../../../llm-dlc/tools/writer_commit.py)

```json
{
  "evidence": {
    "llm-dlc/tools/test_writer_cutover.py": "79d3639d3a6b4ed389ac14ba9ba83ccb4f21710e162dd3596381aba3bac430bc",
    "llm-dlc/tools/writer_commit.py": "264087e52dddd489674b676af0d6b35e8153d022756654b5103bd3f313b1318b"
  },
  "id": "scoped-commit-sizes",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "Git 2.53.0 read roughly 16 MiB to identify changes to one file in a 512-file test with stale index times. Listing selected tracked and untracked paths first cut that to roughly 7 KiB. The writer checks their sizes and asks Git which files changed if any could exceed the limit. The decisions matched the earlier check for all 94 tested selections, including a large unchanged file and a directory with a non-UTF-8 name.",
  "title": "Check scoped commit sizes without reading unrelated content"
}
```
