# Show new differences on previously explained records

Tie each reason to both the original and the accepted answer. Preserve all existing reasons and record IDs. Use the same jj base for finding files and comparing changes to tests and recorded answers.

- [replay.py](../../../../lib/tools/replay.py)
- [test_replay.py](../../../../lib/tools/test_replay.py)
- [known.json](../../../../replays/landings/known.json)
- [known.json](../../../../replays/manifests/known.json)
- [known.json](../../../../replays/setups/known.json)

```json
{
  "evidence": {
    "lib/tools/replay.py": "5cf89defe1d22bc443f2f3a67642e0c45f48f7016116dbdb6c7f715b90e87f20",
    "lib/tools/test_replay.py": "4d32a8470a5d2df1768ae567d8a247c3969789e0f63d09c924cb0bf1550fce38",
    "replays/landings/known.json": "fd662171b79b58b6fe9fd0abb6288f783af5e86ed86e2764f8dbd86ff4a0fdee",
    "replays/manifests/known.json": "32647e5a411aefe86d7887258efbe7bd59d2d1021b8c9840f490b2bafb7037e4",
    "replays/setups/known.json": "1c2af1b3d3fbfcd8ecfe3aac9c54e3b68e8fc48295c2ef3c973086283c58b9d4"
  },
  "id": "replay-accepted-answers",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "Tie each reason to both the original and the accepted answer. Preserve all existing reasons and record IDs. Use the same jj base for finding files and comparing changes to tests and recorded answers.",
  "title": "Show new differences on previously explained records"
}
```
