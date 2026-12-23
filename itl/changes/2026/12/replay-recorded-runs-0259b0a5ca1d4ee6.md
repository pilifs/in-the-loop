# Replay recorded runs at every commit

Today's code answers again what real runs of the tools recorded: which work a landing asks for, how the queue and jobs stand, what a review concludes, how a client's turn ended. A few small cases run at each commit with the quick tests of everything the change reaches, in seconds. The whole recorded history runs before a landing. A difference is a warning with its reason kept.

- [quick_tests.py](../../../../lib/tools/quick_tests.py)
- [replay.py](../../../../lib/tools/replay.py)
- [component.py](../../../../replays/manifests/component.py)
- [component.py](../../../../replays/turns/component.py)

```json
{
  "evidence": {
    "lib/tools/quick_tests.py": "a8b21de2e3f6a9575f46819e67ef643ffb99d9ca24284db8d61ef12c879b5367",
    "lib/tools/replay.py": "2a06b153dd8570f0ec840af8c22cf9b59b0cb304d2ae9d4d780141ddf5ce208a",
    "replays/manifests/component.py": "c05c72e9ea45ec58efb91b6bac0f455b0645dc9100700857e77618f11c051c2b",
    "replays/turns/component.py": "90de53e09db6c3f77540ce81100adbb0f7b20077639a348ce57be8684541dc4b"
  },
  "id": "replay-recorded-runs",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "Today's code answers again what real runs of the tools recorded: which work a landing asks for, how the queue and jobs stand, what a review concludes, how a client's turn ended. A few small cases run at each commit with the quick tests of everything the change reaches, in seconds. The whole recorded history runs before a landing. A difference is a warning with its reason kept.",
  "title": "Replay recorded runs at every commit"
}
```
