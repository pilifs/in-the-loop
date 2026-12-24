# Opening a report looks at the project's main branch

Weeks can pass between a judgment and the moment somebody files it. When the user opens a finished report, the command compares the lines around its cause with the project's main branch of that moment. If they have changed, it says so first and links the file. If the branch cannot be read, it says that too. It makes two plain requests to GitHub and sends nothing.

- [upstream.py](../../../../factory/commands/upstream.py)
- [finding-confirmation.md](../../../../llm-dlc/finding-confirmation.md)
- [test_upstream_results.py](../../../../llm-dlc/tools/test_upstream_results.py)
- [upstream_results.py](../../../../llm-dlc/tools/upstream_results.py)
- [Previous change](../../2026/12/upstream-main-branch-612f6c363a6ab1e3.md)

```json
{
  "evidence": {
    "factory/commands/upstream.py": "70df0c65e32a95f821ce34f61acb1d42e93a2dc44393b2085d868b83c9a5a506",
    "llm-dlc/finding-confirmation.md": "efffb444a035ec33bbe0ac5e64f613122d97bf801fc59a3f8b9003c6fd065405",
    "llm-dlc/tools/test_upstream_results.py": "f00e4a718bcb2e28df918e7f5a9ae672a37aead028f68e87c3fea05f264d1065",
    "llm-dlc/tools/upstream_results.py": "d8bb8914d54ea447a380fd2d25c54c9aa1f6e3b3a26b130cadd603dfcd902d69"
  },
  "id": "upstream-main-branch",
  "kind": "capability",
  "previous": "itl/changes/2026/12/upstream-main-branch-612f6c363a6ab1e3.md",
  "schema": "itl-change/v1",
  "scope": "Weeks can pass between a judgment and the moment somebody files it. When the user opens a finished report, the command compares the lines around its cause with the project's main branch of that moment. If they have changed, it says so first and links the file. If the branch cannot be read, it says that too. It makes two plain requests to GitHub and sends nothing.",
  "title": "Opening a report looks at the project's main branch"
}
```
