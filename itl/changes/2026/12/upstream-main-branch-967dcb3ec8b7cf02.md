# Compare full source ranges when opening a draft

The check used to miss changes inside literal strings, partial-line matches and edits near the end of a range. Keep the source text and match the full lines and context. Ambiguous copies, invalid line numbers and lookup failures prompt a manual comparison. Include the same message in the JSON answer.

- [upstream.py](../../../../factory/commands/upstream.py)
- [test_commands.py](../../../../factory/test_commands.py)
- [test_upstream_results.py](../../../../llm-dlc/tools/test_upstream_results.py)
- [upstream_results.py](../../../../llm-dlc/tools/upstream_results.py)
- [Previous change](../../2026/12/upstream-main-branch-51f17b3823ae3eb8.md)

```json
{
  "evidence": {
    "factory/commands/upstream.py": "bed966820c388204a0caa6a2dd0c888eeecc167caa21bd36ac5be565d8fa6da1",
    "factory/test_commands.py": "bdc26939e24e00da09adc9795ac495d6c9745d85709437c75fb703202e2e3669",
    "llm-dlc/tools/test_upstream_results.py": "e91a64887b07ddc2cacc76cc3024f78873d1904b8eb0e71709274a73eb28497d",
    "llm-dlc/tools/upstream_results.py": "ca3c0b205b37e575e621005dca40908a78c507086b2ed7ad87849c85d52cf009"
  },
  "id": "upstream-main-branch",
  "kind": "correction",
  "previous": "itl/changes/2026/12/upstream-main-branch-51f17b3823ae3eb8.md",
  "schema": "itl-change/v1",
  "scope": "The check used to miss changes inside literal strings, partial-line matches and edits near the end of a range. Keep the source text and match the full lines and context. Ambiguous copies, invalid line numbers and lookup failures prompt a manual comparison. Include the same message in the JSON answer.",
  "title": "Compare full source ranges when opening a draft"
}
```
