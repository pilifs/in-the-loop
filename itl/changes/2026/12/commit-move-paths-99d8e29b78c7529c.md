# Keep a moved file's deletion in the writer's commit

A prepared change could carry the destination of a move and leave the old file in the repository. The writer now sees both paths before applying the requested scope. Copies keep their source.

- [test_writer_unblock.py](../../../../llm-dlc/tools/test_writer_unblock.py)
- [writer_commit.py](../../../../llm-dlc/tools/writer_commit.py)

```json
{
  "evidence": {
    "llm-dlc/tools/test_writer_unblock.py": "1948dae5de80340ce5211e696ec08c72b8afe749b1885c36163f32722382377f",
    "llm-dlc/tools/writer_commit.py": "bbe5dd9246b51379711ee807cc168af16db8e63d7c741afb1786f930ff518f05"
  },
  "id": "commit-move-paths",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "A prepared change could carry the destination of a move and leave the old file in the repository. The writer now sees both paths before applying the requested scope. Copies keep their source.",
  "title": "Keep a moved file's deletion in the writer's commit"
}
```
