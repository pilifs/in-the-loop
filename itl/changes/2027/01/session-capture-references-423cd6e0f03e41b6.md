# Recheck session tools on a fixed capture and journal head

A local reference compares the code under test against one verified redacted cut and a fixed ITL hook report. It detects changed operations even when the totals match. Missing, held or changed inputs stop a check. Only pins, digests and aggregate counts persist.

- [session_tools.py](../../../../factory/clients/session_tools.py)
- [sessions.py](../../../../factory/commands/sessions.py)
- [session_comparison.py](../../../../factory/services/session_comparison.py)
- [test_session_comparison.py](../../../../factory/test_session_comparison.py)
- [made-up-capture.json](../../../../replays/session-tools/made-up-capture.json)
- [session-restructure.md](../../../../session-restructure.md)

```json
{
  "evidence": {
    "factory/clients/session_tools.py": "9ee8c889a6eaf6d290982c4b779709fa48382bdf0f716bc6ae87c30d8cd1565d",
    "factory/commands/sessions.py": "98fbc5db997b769079164f7a6ebbf9c94dfaec2724f9afd24fc9e4bf74e468c4",
    "factory/services/session_comparison.py": "8e70e0fed3d52b13d9fabb5caa618df4347154149bc07f821efee443bca9c93e",
    "factory/test_session_comparison.py": "8e4a4d7aa84d57d60d025cc69ff84fcd3291d6ec5c965cad9205eae068fafd91",
    "replays/session-tools/made-up-capture.json": "5a5374ff9215d76459a73b521157a18b239cd5d7a5eebb624c9f2d7a383f227b",
    "session-restructure.md": "98a44a21c7bb959683309cd5c14a2d97058e0cb80749f47cde48e6c008c19162"
  },
  "id": "session-capture-references",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "A local reference compares the code under test against one verified redacted cut and a fixed ITL hook report. It detects changed operations even when the totals match. Missing, held or changed inputs stop a check. Only pins, digests and aggregate counts persist.",
  "title": "Recheck session tools on a fixed capture and journal head"
}
```
