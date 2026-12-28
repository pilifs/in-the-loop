# Separate saved filter counts from unavailable names

A test handoff retains valid category counts and attempt evidence when the private filter file is lost or inconsistent. The reviewer sees the gap and can recover names from the original file.

- [tests.py](../../../../factory/commands/tests.py)
- [handoff_evidence.py](../../../../lib/tools/handoff_evidence.py)
- [test_handoff_evidence.py](../../../../lib/tools/test_handoff_evidence.py)
- [pairs-adoption-results.md](../../../../llm-dlc/loops/pairs-adoption-results.md)
- [Previous change](../../2026/12/pairs-quick-evidence-869f7ae18691bd08.md)

```json
{
  "brief": "pairs-adoption",
  "evidence": {
    "factory/commands/tests.py": "27ae9b35b10c3257f395cb8b83fddd120e3f96a279429b3f725d2671c6c79e82",
    "lib/tools/handoff_evidence.py": "d6ed73985bd81b86588033d63662b7f4358117bedabe503cb5b8199b54c15b21",
    "lib/tools/test_handoff_evidence.py": "318c067ed427fc1d4e26712ba2f248792bad2d541c035d2ce40aa63f9159be68",
    "llm-dlc/loops/pairs-adoption-results.md": "29bd4cf0b838ce4afa9aeef5a411e184f56ba81b4b1a00495798419d15e462d8"
  },
  "id": "pairs-quick-evidence",
  "kind": "capability",
  "previous": "itl/changes/2026/12/pairs-quick-evidence-869f7ae18691bd08.md",
  "schema": "itl-change/v1",
  "scope": "A test handoff retains valid category counts and attempt evidence when the private filter file is lost or inconsistent. The reviewer sees the gap and can recover names from the original file.",
  "title": "Separate saved filter counts from unavailable names"
}
```
