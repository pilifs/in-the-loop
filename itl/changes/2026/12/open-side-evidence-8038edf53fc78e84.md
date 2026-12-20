# Keep unrelated attempts off open claim sides

An open Java claim can have its own reason. Keep pending and unavailable attempts independently. Reimports preserve exact older inputs, while the claims view marks those links unconfirmed.

- [ARCHITECTURE.md](../../../../ARCHITECTURE.md)
- [factory-events.md](../../../../llm-dlc/factory-events.md)
- [claim_events.py](../../../../llm-dlc/tools/claim_events.py)
- [factory_events.py](../../../../llm-dlc/tools/factory_events.py)
- [test_factory_events.py](../../../../llm-dlc/tools/test_factory_events.py)

```json
{
  "evidence": {
    "ARCHITECTURE.md": "08c59c459b7dbb8cd5b904b53bfbb94ecad6caad2aa3bc211d34a4fbfc17be22",
    "llm-dlc/factory-events.md": "9206c59578c89535c0652c13f3bd3f2ed2a68b06257b34afd2b95d33e8651bae",
    "llm-dlc/tools/claim_events.py": "147894f7aa6519e93fb587c5ed5b5385d182bbd20113d3dd3629b6fb5dbe0375",
    "llm-dlc/tools/factory_events.py": "eb7ecffd0146f97d164a1ad2b24e2d519274684ce49dd19c8e82e2fecda98632",
    "llm-dlc/tools/test_factory_events.py": "fe14e304a3bf50fab61dfd114117859520b10f89450f5033e37a589fb01773c3"
  },
  "id": "open-side-evidence",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "An open Java claim can have its own reason. Keep pending and unavailable attempts independently. Reimports preserve exact older inputs, while the claims view marks those links unconfirmed.",
  "title": "Keep unrelated attempts off open claim sides"
}
```
