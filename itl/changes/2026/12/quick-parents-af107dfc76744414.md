# Stop a quick check when a parent cannot settle an edit

A matching method in any parent keeps the time filter. A failed read needs independent evidence that the file was absent. If a slow method still needs comparison, both preview and execution stop before tests, builds or replays. The runner and Factory identify the affected file and revision without printing source or command output.

- [changes.py](../../../../factory/commands/changes.py)
- [tests.py](../../../../factory/commands/tests.py)
- [README.md](../../../../lib/README.md)
- [quick_tests.py](../../../../lib/tools/quick_tests.py)
- [test_costs.py](../../../../lib/tools/test_costs.py)
- [test_quick_history.py](../../../../lib/tools/test_quick_history.py)

```json
{
  "evidence": {
    "factory/commands/changes.py": "b169e38a82bf4889898e296ce38535d5c8ef2dfa76d718f0f566d1bbe50a1d02",
    "factory/commands/tests.py": "d97ba147ee997cb24a498de00beb2852c7ebe08ec9f7d72aab5eff97f02af218",
    "lib/README.md": "26956451bf6cd8d40df9db9a03afddf2debf717fbb2b27cbc800ba376db9b8e9",
    "lib/tools/quick_tests.py": "7a8cc4daba2e53080523723b1f69f7e56b8791255872ac419f78809d7c48ca3c",
    "lib/tools/test_costs.py": "2fcb4f9a31cb584333dd0ab55b9ed7cb52356db4b1dddbf53684b1d6a8bcb61f",
    "lib/tools/test_quick_history.py": "24b6b3d6ef0c675019c99b00818b012d736eb500aefb4830ef05f6a113a76625"
  },
  "id": "quick-parents",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "A matching method in any parent keeps the time filter. A failed read needs independent evidence that the file was absent. If a slow method still needs comparison, both preview and execution stop before tests, builds or replays. The runner and Factory identify the affected file and revision without printing source or command output.",
  "title": "Stop a quick check when a parent cannot settle an edit"
}
```
