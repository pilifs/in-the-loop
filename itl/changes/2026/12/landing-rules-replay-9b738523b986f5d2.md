# Include job results and review intake in historical replays

Older code chose receipt observations and review jobs in separate handlers. The replay gives them recorded files and stops the old intake at the call to register. All 70 cases ran on five revisions. Deliberately varying each old decision changed the replay answers.

- [files.py](../../../../factory/rules/files.py)
- [replay.py](../../../../lib/tools/replay.py)
- [test_replay.py](../../../../lib/tools/test_replay.py)
- [component.py](../../../../replays/landings/component.py)
- [component.py](../../../../replays/reviews/component.py)
- [Previous change](../../2026/12/landing-rules-replay-0d8d49a29ee531e0.md)

```json
{
  "evidence": {
    "factory/rules/files.py": "f2bcf7f1a6922d6d05b56eb78b7a9ad20bb147316db320ba333e29bc3c00755a",
    "lib/tools/replay.py": "1da97a5a05dee094eb2e61f023692c04c5e08d920bc6c2cb92d289675d06aa3d",
    "lib/tools/test_replay.py": "971cc157d7c7d27c7800c6a1ab93f945199c4bb8a792a5d376787496d4e012b2",
    "replays/landings/component.py": "a6b4b9098a7b9ad925df9344a5bd018cb8a8cfb61eeca4aa7d7fef0ee00eac5a",
    "replays/reviews/component.py": "c25dfa4a59ab116456e3fc331a7c02f5db7157420a466ba22102982d0e234ac2"
  },
  "id": "landing-rules-replay",
  "kind": "correction",
  "previous": "itl/changes/2026/12/landing-rules-replay-0d8d49a29ee531e0.md",
  "schema": "itl-change/v1",
  "scope": "Older code chose receipt observations and review jobs in separate handlers. The replay gives them recorded files and stops the old intake at the call to register. All 70 cases ran on five revisions. Deliberately varying each old decision changed the replay answers.",
  "title": "Include job results and review intake in historical replays"
}
```
