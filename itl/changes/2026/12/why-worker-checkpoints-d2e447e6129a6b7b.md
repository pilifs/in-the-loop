# Trace OpenCode and Pi actions through verified worker checkpoints

Optional commit and job reports require the host attempt, a matching one-turn import and tool pair, and the action receipt in the same journal. Missing evidence keeps attribution open. Failure tags cover both clients.

- [worker.rs](../../../../engine/cli/tests/agents/worker.rs)
- [test_commit_origin.py](../../../../factory/test_commit_origin.py)
- [test_evidence_tags.py](../../../../llm-dlc/tools/test_evidence_tags.py)
- [test_offline_transcript.py](../../../../llm-dlc/tools/test_offline_transcript.py)

```json
{
  "evidence": {
    "engine/cli/tests/agents/worker.rs": "f449c70c15479d94d7b7427ca59696359518f55dbf9a9b486b8b5e8d808d1046",
    "factory/test_commit_origin.py": "f201c15e5e4d1faea5214ed75635c8d425b11813a9d9b86715e530a6653f16dc",
    "llm-dlc/tools/test_evidence_tags.py": "3aead964ac9187552de1f5b59b2dab376f5447158ed56c799d6e49532ce967f7",
    "llm-dlc/tools/test_offline_transcript.py": "0f1288941ab8b7cd183a2e5555da4e1e7839b3bbe0252a77c03ac47fc81ea370"
  },
  "id": "why-worker-checkpoints",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "Optional commit and job reports require the host attempt, a matching one-turn import and tool pair, and the action receipt in the same journal. Missing evidence keeps attribution open. Failure tags cover both clients.",
  "title": "Trace OpenCode and Pi actions through verified worker checkpoints"
}
```
