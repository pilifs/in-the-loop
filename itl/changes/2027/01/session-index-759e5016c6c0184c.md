# Keep launcher evidence with the exact indexed thread cuts

The index compares supplied launcher events and pinned hook reports with the current family, preserving unmatched evidence. Rebuilding emits no events.

- [itl_session_index.py](../../../../core/engine/python/itl_session_index.py)
- [session-index.md](../../../../core/engine/python/session-index.md)
- [test_index_attempts.py](../../../../core/engine/python/test_index_attempts.py)
- [Previous change](../../2027/01/session-index-fa89667c8d0b3aa0.md)

```json
{
  "evidence": {
    "core/engine/python/itl_session_index.py": "515d8169d3413c1820e4fd759b3e8885d792a869e05b8862894ad45ec3bb842e",
    "core/engine/python/session-index.md": "f7b264ef4b50f22b0335b3653f87cacdd70399e0660ba9cfab967f3587645ae9",
    "core/engine/python/test_index_attempts.py": "32a5cd3124cc8efea080d24736ef5333cb328651d1621c419cc6c2bae8792009"
  },
  "id": "session-index",
  "kind": "capability",
  "previous": "itl/changes/2027/01/session-index-fa89667c8d0b3aa0.md",
  "schema": "itl-change/v1",
  "scope": "The index compares supplied launcher events and pinned hook reports with the current family, preserving unmatched evidence. Rebuilding emits no events.",
  "title": "Keep launcher evidence with the exact indexed thread cuts"
}
```
