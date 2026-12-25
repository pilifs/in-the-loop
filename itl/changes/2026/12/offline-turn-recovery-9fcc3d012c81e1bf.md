# Resume an offline session after a confirmed turn failure

OpenCode and Pi retain the failed or cancelled turn and its usage. A verified terminal observation and a receipt for the exact attempt release the binding. Unconfirmed deliveries remain pending. ITL replay keeps unfinished tool calls within their original turn.

- [checkpoints.rs](../../../../engine/cli/src/events/checkpoints.rs)
- [continuity.py](../../../../factory/clients/continuity.py)
- [managed_worker.py](../../../../factory/clients/managed_worker.py)
- [trial_transport.py](../../../../factory/clients/trial_transport.py)
- [harness_trial.py](../../../../factory/harness_trial.py)
- [test_offline_transcript.py](../../../../llm-dlc/tools/test_offline_transcript.py)

```json
{
  "evidence": {
    "engine/cli/src/events/checkpoints.rs": "529ffbc839e0814560978840059b5fced4bc6015ea27e51b7a7312ecb997e957",
    "factory/clients/continuity.py": "5243d62ab20bb1b6d1f6c89dbdeb75f06a196c7b123076afffe15305b42d3af2",
    "factory/clients/managed_worker.py": "a06f42aecac64e2e30f39264e10c5b75a33206a2b10a272e63303c3df55e1066",
    "factory/clients/trial_transport.py": "e9ed6728d19815303511cddf9d25ee78a74db58ab32190442c08b04599d6706c",
    "factory/harness_trial.py": "cc9c8d20cd71ceb54eb2722abe438f7aaed6f7bffdd03b99028774188b5ffed9",
    "llm-dlc/tools/test_offline_transcript.py": "25085a3efd0bf6477337b81e714696e1e44a83cfcb48be43fcaeb75fd85ba257"
  },
  "id": "offline-turn-recovery",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "OpenCode and Pi retain the failed or cancelled turn and its usage. A verified terminal observation and a receipt for the exact attempt release the binding. Unconfirmed deliveries remain pending. ITL replay keeps unfinished tool calls within their original turn.",
  "title": "Resume an offline session after a confirmed turn failure"
}
```
