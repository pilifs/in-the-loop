# Check a provider across interfaces and distinguish missing tools from conflicts

Factory inventories a provider without loading it. An optional reduced fallback excuses absence or an unpinned tool. Conflicting pins, drift and inconclusive probes block the check.

- [tools.py](../../../../factory/commands/tools.py)
- [plugin_tools.py](../../../../lib/tools/plugin_tools.py)
- [test_source_lint.py](../../../../lib/tools/test_source_lint.py)
- [made-up-plugin-policy.json](../../../../replays/source-lint/made-up-plugin-policy.json)

```json
{
  "evidence": {
    "factory/commands/tools.py": "df7df504f1d207396cb89edc0ced946eedf43fecf3dd5f570afa6b2b53a7d91a",
    "lib/tools/plugin_tools.py": "48b8c0a0c98dc5c4a61fed0e7a5fd6555e666def66c53f583d45a8261ebebe6a",
    "lib/tools/test_source_lint.py": "a58d53a332e4fe8fe3c82d725f4286f57460c4b0a63ae20b2ae25e8765dc2029",
    "replays/source-lint/made-up-plugin-policy.json": "29e36216adefed86ef5195c89d1014d24816b2749b9c6dba74e7d4c0a2678655"
  },
  "id": "plugin-tool-inventory",
  "kind": "decision",
  "schema": "itl-change/v1",
  "scope": "Factory inventories a provider without loading it. An optional reduced fallback excuses absence or an unpinned tool. Conflicting pins, drift and inconclusive probes block the check.",
  "title": "Check a provider across interfaces and distinguish missing tools from conflicts"
}
```
