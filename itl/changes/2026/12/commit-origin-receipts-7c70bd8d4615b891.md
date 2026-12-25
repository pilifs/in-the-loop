# Keep commit turn intervals within the recorded evidence

A successful retry closes the original pinned attempt. An intervening commit with no trustworthy marker or a reversal in recorded order withholds the affected interval. Linked Claude and agy commands can locate their recorded sessions, including agy child calls.

- [hooks.rs](../../../../engine/cli/src/events/hooks.rs)
- [origin.rs](../../../../engine/cli/src/events/origin.rs)
- [provenance.rs](../../../../engine/cli/src/provenance.rs)
- [agents.rs](../../../../engine/cli/tests/agents.rs)
- [test_landing_record.py](../../../../llm-dlc/tools/test_landing_record.py)
- [Previous change](../../2026/12/commit-origin-receipts-247dbdeb7f403b75.md)

```json
{
  "evidence": {
    "engine/cli/src/events/hooks.rs": "0c7ffac8a699ce0116c6cfa7db1aa79e6d1e0df1ab77949171ad5182c1fad5c2",
    "engine/cli/src/events/origin.rs": "660d2e132d860e522e98adcfc69d674e1546dbdb408af8d87114f035894225a4",
    "engine/cli/src/provenance.rs": "6e1b41d7797affdd0271eefca70d92f3fafe8cc26aff8b07bafab107c688f17b",
    "engine/cli/tests/agents.rs": "911bc34c7317f17f90a9d5a1a9044540955ace226bcea63576aaf1cedd761d79",
    "llm-dlc/tools/test_landing_record.py": "08e946ab9d6aea71585f3d87332ad11e566df1a20852ddaa5fa765d48183684d"
  },
  "id": "commit-origin-receipts",
  "kind": "capability",
  "previous": "itl/changes/2026/12/commit-origin-receipts-247dbdeb7f403b75.md",
  "schema": "itl-change/v1",
  "scope": "A successful retry closes the original pinned attempt. An intervening commit with no trustworthy marker or a reversal in recorded order withholds the affected interval. Linked Claude and agy commands can locate their recorded sessions, including agy child calls.",
  "title": "Keep commit turn intervals within the recorded evidence"
}
```
