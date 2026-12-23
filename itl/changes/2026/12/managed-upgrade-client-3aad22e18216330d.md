# Check the moved recording client before upgrading a stopped worker

The upgrade preview now checks the same launcher and client implementation as the controller. Both the original and split layouts work. A redirected file fails before the worker moves.

- [preparation_upgrade.py](../../../../factory/briefs/preparation_upgrade.py)
- [managed_recording.py](../../../../llm-dlc/tools/managed_recording.py)
- [test_preparation_upgrade.py](../../../../llm-dlc/tools/test_preparation_upgrade.py)

```json
{
  "evidence": {
    "factory/briefs/preparation_upgrade.py": "dcf2569ca641c2a48e0d0976911eaa6241bfbe444cdc1c8728579f7a6377cdf3",
    "llm-dlc/tools/managed_recording.py": "0cd1962a6430cfb3cbed06c0fdbbaa06c457cb1ffbba32ff6f25e98b7803b759",
    "llm-dlc/tools/test_preparation_upgrade.py": "63acb47f27f2ddbb8486fe31eb37ae6b61a32486fbab27f2431a09894e378336"
  },
  "id": "managed-upgrade-client",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "The upgrade preview now checks the same launcher and client implementation as the controller. Both the original and split layouts work. A redirected file fails before the worker moves.",
  "title": "Check the moved recording client before upgrading a stopped worker"
}
```
