# Count confirmed briefs and live decisions in the dark run

The switch report now counts each controller entry once, excludes imported history and backwards times, and keeps history open while a comparison is missing. Invalid status data leaves factory now available and a later pass can rebuild the summary.

- [README.md](../../../../factory/README.md)
- [dark.py](../../../../factory/commands/dark.py)
- [dark_run.py](../../../../factory/services/dark_run.py)
- [test_dark_run.py](../../../../factory/test_dark_run.py)
- [component.py](../../../../replays/landings/component.py)

```json
{
  "evidence": {
    "factory/README.md": "bc62dd257f3a593d998d216f9f8a2ba30b9a9ee4f0d126ea0eccb3b3077b6c16",
    "factory/commands/dark.py": "76348c09bc22171fd1fd43ec3b92b3de0a561cb306bba866a994573240833021",
    "factory/services/dark_run.py": "d5ead21ed6043ef6b5e9fc92d70effd83e0da4348650e25908ec4055d56d2323",
    "factory/test_dark_run.py": "8c35e7816b9ae7331fe47a4df40b512619454d1ec67ada273b7457a0729256fa",
    "replays/landings/component.py": "cb361296ad14a87efad0c12966182ffc00652b4c7831e1e955ef7b366f41c5f4"
  },
  "id": "dark-run-evidence",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "The switch report now counts each controller entry once, excludes imported history and backwards times, and keeps history open while a comparison is missing. Invalid status data leaves factory now available and a later pass can rebuild the summary.",
  "title": "Count confirmed briefs and live decisions in the dark run"
}
```
