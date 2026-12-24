# Check OpenCode and Pi session continuity offline

Private bindings keep the loop identifier separate from the native conversation. Synthetic replays check OpenCode delivery and execution against the same message, and Pi settlement against the selected branch and saved prefix. Both clients remain outside queue dispatch.

- [continuity.py](../../../../factory/clients/continuity.py)
- [opencode_client.py](../../../../factory/clients/opencode_client.py)
- [pi_client.py](../../../../factory/clients/pi_client.py)
- [test_client_continuity.py](../../../../llm-dlc/tools/test_client_continuity.py)

```json
{
  "evidence": {
    "factory/clients/continuity.py": "97c2dd1caf7c51549b5ab1d1e94e8783e9949b11478d64a2591ef6a84feb338a",
    "factory/clients/opencode_client.py": "cbdf1e756477c40717bd484ac9ffe1ca1e1614dd14f053fcd2f3f933d1640604",
    "factory/clients/pi_client.py": "bcccb7a6036632ea3e9f1cbf6ae3a4f5f07acccaa482ccab06c4ccda49bbe76a",
    "llm-dlc/tools/test_client_continuity.py": "391d45c659bb8fd2c9cdcf258e2cba1577030174941fa7100f65c29132d43fb5"
  },
  "id": "client-continuity",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "Private bindings keep the loop identifier separate from the native conversation. Synthetic replays check OpenCode delivery and execution against the same message, and Pi settlement against the selected branch and saved prefix. Both clients remain outside queue dispatch.",
  "title": "Check OpenCode and Pi session continuity offline"
}
```
