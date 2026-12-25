# Tests can no longer reach a live Antigravity client

The test runner guards claude, codex and agy, passes on no program that the machine names for a client, and protects measured runs too. The guards no longer repeat arguments.

- [test_costs.py](../../../../lib/tools/test_costs.py)
- [agy](../../../../lib/tools/test_guards/agy)
- [test_test_costs.py](../../../../lib/tools/test_test_costs.py)
- [test_agent_client.py](../../../../llm-dlc/tools/test_agent_client.py)

```json
{
  "evidence": {
    "lib/tools/test_costs.py": "a145a69d64aec6528279e6fea01f19fa929badf358c6d058692230fb968314b2",
    "lib/tools/test_guards/agy": "4a93c6812a20d5f8a2b82c0a154bd9efda218b290bbdabe44fa698eeb9606698",
    "lib/tools/test_test_costs.py": "5dbed0d4be6c4f3714829229f371506543a8e70fcf751e04b0672334c5094a37",
    "llm-dlc/tools/test_agent_client.py": "1a9ad82bdab04c8ea5a3905065dc73258a3ecde76f31bd84bdedeb11f3b6da6b"
  },
  "id": "offline-test-guards",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "The test runner guards claude, codex and agy, passes on no program that the machine names for a client, and protects measured runs too. The guards no longer repeat arguments.",
  "title": "Tests can no longer reach a live Antigravity client"
}
```
