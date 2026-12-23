# Keep every decision independent of what it records

A launch, a queue step, an early setup, a verdict, a stop and a landing give the same answer when the queue file can't be read, the ledger can't be opened, or the record can't be described or written. Each read is back in the place and order it had before decisions were saved.

- [decided.py](../../../../factory/base/decided.py)
- [person.py](../../../../factory/base/person.py)
- [brief_queue.py](../../../../factory/briefs/brief_queue.py)
- [early_dispatch.py](../../../../factory/briefs/early_dispatch.py)
- [launch_look.py](../../../../factory/briefs/launch_look.py)
- [single_run.py](../../../../factory/briefs/single_run.py)
- [writer_runs.py](../../../../factory/briefs/writer_runs.py)
- [landing_record.py](../../../../factory/landing/landing_record.py)
- [writer_workspace.py](../../../../factory/landing/writer_workspace.py)
- [test_base.py](../../../../factory/test_base.py)
- [test_writer_cutover.py](../../../../llm-dlc/tools/test_writer_cutover.py)

```json
{
  "evidence": {
    "factory/base/decided.py": "1a2250f8a0098e7bef3bffe234a863b7f188233149c504677a8807fc02ed383e",
    "factory/base/person.py": "411f3edb11aab8a18d25dd3cd74808af78fd587ccec8d04a9a90e3b17c62e9ab",
    "factory/briefs/brief_queue.py": "71da07de4a77627b2e3c710691f04a9ad9303d8b3fe8b485c9b74ac0c9b0b486",
    "factory/briefs/early_dispatch.py": "71c2e27d6b87a087fabe4adeb841515db8958ee0ab64ba03e43d9fe6c6a5eba1",
    "factory/briefs/launch_look.py": "563617508aa2518782802d67267cb93332c94f93f899850910092dc901c6d015",
    "factory/briefs/single_run.py": "6d7b91ef36b281f2b0f5f262d728b24e7df22c7392cbce2ce2db698afdb634ea",
    "factory/briefs/writer_runs.py": "bb18ccfbeb0c2952cc5d64adc09774f999938ec36febeb8f94b0eb7615497a1a",
    "factory/landing/landing_record.py": "adb5248aac75387de818130ee10ebc184f8749d4fd12fd7663a43cadd6aa9a83",
    "factory/landing/writer_workspace.py": "c224593a508d1b2521915716f4600b42f9875c02afe619e5b785118291c2fa93",
    "factory/test_base.py": "aad89e2d35199db18b414eae910d2318117226a491b56638cd0de29de93f2576",
    "llm-dlc/tools/test_writer_cutover.py": "cbd5839799857d08f9494eaca065f08918dfe0c3647ab07e5e21f99163a7aac3"
  },
  "id": "records-never-decide",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "A launch, a queue step, an early setup, a verdict, a stop and a landing give the same answer when the queue file can't be read, the ledger can't be opened, or the record can't be described or written. Each read is back in the place and order it had before decisions were saved.",
  "title": "Keep every decision independent of what it records"
}
```
