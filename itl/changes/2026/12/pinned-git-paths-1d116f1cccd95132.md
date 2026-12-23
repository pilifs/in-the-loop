# Keep file names and contents paired in pinned Git reads

Git quoted non-ASCII and special names in a file list. A newline in a requested name split the batch input so the reader returned another file’s contents. Use NUL-separated tree names and the NUL batch protocol for names that need it. A disposable Git tree covers quotes, a tab, accents, binary bytes, a missing entry, duplicate paths and two distinct files with a shared prefix.

- [git_pinned.py](../../../../factory/base/git_pinned.py)
- [test_base.py](../../../../factory/test_base.py)

```json
{
  "evidence": {
    "factory/base/git_pinned.py": "6c3299489ff4bece2cde0f2b6a0c14cae3779635892fbb0875801120252db4ab",
    "factory/test_base.py": "2c241f8b59d318e3b0b08f077fe926458435d450ea3decfe8a02fe2e45af5a7e"
  },
  "id": "pinned-git-paths",
  "kind": "regression",
  "schema": "itl-change/v1",
  "scope": "Git quoted non-ASCII and special names in a file list. A newline in a requested name split the batch input so the reader returned another file’s contents. Use NUL-separated tree names and the NUL batch protocol for names that need it. A disposable Git tree covers quotes, a tab, accents, binary bytes, a missing entry, duplicate paths and two distinct files with a shared prefix.",
  "title": "Keep file names and contents paired in pinned Git reads"
}
```
