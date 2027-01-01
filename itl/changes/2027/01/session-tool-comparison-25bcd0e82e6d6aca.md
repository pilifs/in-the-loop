# Keep helper turns and uncertain tool outcomes distinct

The offline comparison excludes marked helpers from root matches, preserves explicit cancellations and late results, and detects contradictory hook ends and exit evidence. Unknown calls remain visible. Synthetic checks cover both possible IDs for an intercepted patch.

- [itl_sessions.py](../../../../engine/python/itl_sessions.py)
- [session_tools.py](../../../../factory/clients/session_tools.py)
- [test_session_tools.py](../../../../factory/test_session_tools.py)
- [made-up-cancelled.json](../../../../replays/session-tools/made-up-cancelled.json)
- [made-up-helper.json](../../../../replays/session-tools/made-up-helper.json)
- [session-restructure.md](../../../../session-restructure.md)
- [Previous change](../../2027/01/session-tool-comparison-9bf198f8409d694a.md)

```json
{
  "evidence": {
    "engine/python/itl_sessions.py": "6b209235fe7ca04278b65a5813189b5c0d5168ff498df17f2b5e97b551e47e37",
    "factory/clients/session_tools.py": "04ccdc5316be90f4e9cc469e7fc4b220cb79d6935dcdc70fc1aca7c8f3651f16",
    "factory/test_session_tools.py": "c7fe4e2d75ef405618274a55e6a79ed0467d7ceb1fc93a2938df2b1b9bed0955",
    "replays/session-tools/made-up-cancelled.json": "504fde7cee6150e25715828c9dc8777243a1d1876830c562ad696fb152866c38",
    "replays/session-tools/made-up-helper.json": "a183500e426922da8dbdc685c6a3d1b662e286ddd060da4bb78666d566c59671",
    "session-restructure.md": "06a76f17754ffba66f2a2301a8919b881db3556834d93be0068d84eff867843b"
  },
  "id": "session-tool-comparison",
  "kind": "correction",
  "previous": "itl/changes/2027/01/session-tool-comparison-9bf198f8409d694a.md",
  "schema": "itl-change/v1",
  "scope": "The offline comparison excludes marked helpers from root matches, preserves explicit cancellations and late results, and detects contradictory hook ends and exit evidence. Unknown calls remain visible. Synthetic checks cover both possible IDs for an intercepted patch.",
  "title": "Keep helper turns and uncertain tool outcomes distinct"
}
```
