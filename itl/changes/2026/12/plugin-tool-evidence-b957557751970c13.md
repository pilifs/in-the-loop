# Check plugin requirements against toolchain pins and local versions

Factory reports direct requirements for an operation, the provider selection and source digests. Pin-only checks use no local probes. Neither mode loads providers or grants execution permission.

- [tools.py](../../../../factory/commands/tools.py)
- [plugin_tools.py](../../../../lib/tools/plugin_tools.py)
- [test_source_lint.py](../../../../lib/tools/test_source_lint.py)
- [made-up-plugin-tools.json](../../../../replays/source-lint/made-up-plugin-tools.json)

```json
{
  "evidence": {
    "factory/commands/tools.py": "0ee8119d507b3e8b2c6713838b08617cd0c09e4524960039c5d8bcf0803f64b2",
    "lib/tools/plugin_tools.py": "9b64acb51ae89a8bd6682d018456286ecb59f067dc5dc3ef34401637174ccf04",
    "lib/tools/test_source_lint.py": "ce4ff119af2a57182d554eb2094bafed855528ca6bc8cc5143a709d74c37beb8",
    "replays/source-lint/made-up-plugin-tools.json": "9226ca52df51cf8c8bee7df63ad0c6fe844649d3b6cbb4b098e187f881a0f70b"
  },
  "id": "plugin-tool-evidence",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "Factory reports direct requirements for an operation, the provider selection and source digests. Pin-only checks use no local probes. Neither mode loads providers or grants execution permission.",
  "title": "Check plugin requirements against toolchain pins and local versions"
}
```
