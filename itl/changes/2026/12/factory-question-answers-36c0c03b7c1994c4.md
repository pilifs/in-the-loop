# Keep factory questions read-only and report unavailable answers

A commit lookup in a disposable checkout created a missing writer ledger and reported no follow-up work. The command now opens the ledger read-only, follows the same Git history as the writer and handles empty subjects. The overview keeps runs, runner status, drains and source requests in JSON. A stopped run appears once in the text. An unreadable queue or an absent watcher produces a recorded refusal.

- [changes.py](../../../../factory/commands/changes.py)
- [now.py](../../../../factory/commands/now.py)
- [queue.py](../../../../factory/commands/queue.py)
- [runs.py](../../../../factory/commands/runs.py)
- [test_commands.py](../../../../factory/test_commands.py)

```json
{
  "evidence": {
    "factory/commands/changes.py": "2f6378afba913127aba5356e3da7b43f1a8e14b29008b5ed2fefe1f8698a5456",
    "factory/commands/now.py": "899042c4ea3c5b62474164de652a92a937f70c933cb95947741b5870b2c790c1",
    "factory/commands/queue.py": "d12409dabf4ab555462d10c7a4095a44c08bbd2ae0063e6ce511ac85957dd250",
    "factory/commands/runs.py": "4aef3bdf15c84a1f66dbc68499a1cd6ab63fa644339c466749b76b5b781cb048",
    "factory/test_commands.py": "668385f1824f02bfb137c6c00bd4a40c0d28b3fbf99365484f1935ebaabfced0"
  },
  "id": "factory-question-answers",
  "kind": "regression",
  "schema": "itl-change/v1",
  "scope": "A commit lookup in a disposable checkout created a missing writer ledger and reported no follow-up work. The command now opens the ledger read-only, follows the same Git history as the writer and handles empty subjects. The overview keeps runs, runner status, drains and source requests in JSON. A stopped run appears once in the text. An unreadable queue or an absent watcher produces a recorded refusal.",
  "title": "Keep factory questions read-only and report unavailable answers"
}
```
