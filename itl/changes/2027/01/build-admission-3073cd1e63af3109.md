# Recognize both command loader locations during build migration

Factory detects the same literal module and tool uses through either loader. Keep the short-name restriction and queue warning in both command trees. Check selected and stale revisions with the admitted checker before and after separate checker and rule moves.

- [references.py](../../../../factory/base/references.py)
- [test_build_admission.py](../../../../factory/test_build_admission.py)
- [test_references.py](../../../../factory/test_references.py)
- [made-up-build-loaders.json](../../../../replays/deprecations/made-up-build-loaders.json)

```json
{
  "evidence": {
    "factory/base/references.py": "7a315b30515c768e24b9e772f9ba1d607d76af93a1cd368bde040dd781eadd5c",
    "factory/test_build_admission.py": "a2174595b01b965f793ed4dba44f434597f031b542c79ba70fbec8e98eaecae1",
    "factory/test_references.py": "4e4be0b57cdbd4d6f99b86c4f0c0f3d0b604b8fef3e1ecaeecf7f2272fc5c977",
    "replays/deprecations/made-up-build-loaders.json": "4314758e7ec5618da346d988a65c99c05dd334b88027adeab4008da568766574"
  },
  "id": "build-admission",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "Factory detects the same literal module and tool uses through either loader. Keep the short-name restriction and queue warning in both command trees. Check selected and stale revisions with the admitted checker before and after separate checker and rule moves.",
  "title": "Recognize both command loader locations during build migration"
}
```
