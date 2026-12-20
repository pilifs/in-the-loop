# Keep a stop bound to its original live controller

Check the active launch under the writer lock before cancellation and recheck the leg and process identity under the command lock before delivery. Accept extra metadata on the same controller. A reused PID cannot confirm a reservation. A dead predecessor still permits recovery. Use the newest end event after a delayed poll.

- [single_run.py](../../../../llm-dlc/tools/single_run.py)
- [test_single_run.py](../../../../llm-dlc/tools/test_single_run.py)
- [test_writer_unblock.py](../../../../llm-dlc/tools/test_writer_unblock.py)
- [writer_runs.py](../../../../llm-dlc/tools/writer_runs.py)

```json
{
  "evidence": {
    "llm-dlc/tools/single_run.py": "419c56a21f6ec4b5eea59737aca7f13ca8a6122eb5fe8d583d0998f2529d8ae5",
    "llm-dlc/tools/test_single_run.py": "217194912fd3e7ce73ad862886a46e5addea2759cc6acc675d91bdc7c4d5b0fe",
    "llm-dlc/tools/test_writer_unblock.py": "7ddd42e4365622587a618fe15506539365b23b0e96200dadcdd2d420183fdf81",
    "llm-dlc/tools/writer_runs.py": "ca13e6db210709f5f0b34f329a88018153b1a20ba198b273bd91790d3b86d8a5"
  },
  "id": "stop-launch-identity",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "Check the active launch under the writer lock before cancellation and recheck the leg and process identity under the command lock before delivery. Accept extra metadata on the same controller. A reused PID cannot confirm a reservation. A dead predecessor still permits recovery. Use the newest end event after a delayed poll.",
  "title": "Keep a stop bound to its original live controller"
}
```
