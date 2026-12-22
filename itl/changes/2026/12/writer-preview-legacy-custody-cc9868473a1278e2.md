# Check legacy trace bytes without archiving them during preview

A dry run could seal a legacy gzip into the private archive, queue transfer and record a temporary merge as its source. A preview now checks closure, encoding, digest, length and available space without creating occurrences. Actual admission still takes custody. Tests cover absent and existing archives, damaged inputs and a full disk.

- [artifacts.py](../../../../llm-dlc/tools/artifacts.py)
- [test_artifacts.py](../../../../llm-dlc/tools/test_artifacts.py)
- [test_commit_writer.py](../../../../llm-dlc/tools/test_commit_writer.py)
- [writer_checks.py](../../../../llm-dlc/tools/writer_checks.py)
- [writer_workspace.py](../../../../llm-dlc/tools/writer_workspace.py)

```json
{
  "evidence": {
    "llm-dlc/tools/artifacts.py": "25741589cb4791e4f896cd3735945727abb45def01f364546a038589ec8667ba",
    "llm-dlc/tools/test_artifacts.py": "f802185ad1f9f61ec989d24529473441b75e74644814977f236021b0ea26a903",
    "llm-dlc/tools/test_commit_writer.py": "4b36641e42838ed3f5523704c71e5157f3030b4a63e2a91ddd2329105edfb528",
    "llm-dlc/tools/writer_checks.py": "d87ce0e047824d28e6c2247425c45a9b6a79d54b360a70925956ae4bca675a60",
    "llm-dlc/tools/writer_workspace.py": "5ce20d11095284e98c329e2bd9e0e2fa88d09bdeca56a4caca302ba03f4f037f"
  },
  "id": "writer-preview-legacy-custody",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "A dry run could seal a legacy gzip into the private archive, queue transfer and record a temporary merge as its source. A preview now checks closure, encoding, digest, length and available space without creating occurrences. Actual admission still takes custody. Tests cover absent and existing archives, damaged inputs and a full disk.",
  "title": "Check legacy trace bytes without archiving them during preview"
}
```
