# Share a memory limit across replay workers

Each worker used to have its own 2 GiB allowance. Inline replay experiments now share 1 GiB and one minute across the whole process tree. Scratch scripts can use the same launcher. Replacing each saved case atomically protects it from an interrupted write.

- [README.md](../../../../lib/README.md)
- [experiment.py](../../../../lib/tools/experiment.py)
- [replay.py](../../../../lib/tools/replay.py)
- [test_replay.py](../../../../lib/tools/test_replay.py)

```json
{
  "evidence": {
    "lib/README.md": "a357451ef77c9226bef12806085a2af10b320301466262f71662f0d5e598804d",
    "lib/tools/experiment.py": "e94b0379269c28200336e5133b581ef83be99f96212b144f99f88ab2336cb8f4",
    "lib/tools/replay.py": "8b8878c80b36756ed96f97dfec475184d00a0c246b78cba5ba6a945b440f4daa",
    "lib/tools/test_replay.py": "40dcc44f02358cc2bd36349b221e34f8840f51dc4d00fc1b44d0baf45516993d"
  },
  "id": "replay-experiment-limits",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "Each worker used to have its own 2 GiB allowance. Inline replay experiments now share 1 GiB and one minute across the whole process tree. Scratch scripts can use the same launcher. Replacing each saved case atomically protects it from an interrupted write.",
  "title": "Share a memory limit across replay workers"
}
```
