# Compare tests against one deliberate change at a time

Render a changed module once before parallel trials, require a successful baseline and count only tests that actually ran. Preserve the outer replay guard in nested calls and retain old cases when reselection fails.

- [replay.py](../../../../lib/tools/replay.py)
- [test_replay.py](../../../../lib/tools/test_replay.py)

```json
{
  "evidence": {
    "lib/tools/replay.py": "e54dd71e1aad5f80a26b47633c870e6d141c125e80a807469adf036d2eeaf92d",
    "lib/tools/test_replay.py": "dc449b09899fe123290e32ad2eeaaabbed340cdb6c3a12fbb5cedd95d0f7653f"
  },
  "id": "replay-mutation-trials",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "Render a changed module once before parallel trials, require a successful baseline and count only tests that actually ran. Preserve the outer replay guard in nested calls and retain old cases when reselection fails.",
  "title": "Compare tests against one deliberate change at a time"
}
```
