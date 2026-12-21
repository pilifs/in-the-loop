# Trace a compaction change across sessions and briefs

The watcher preserves the measured handover through an interrupted review launch. Offline replay checks a snapshot and follows a changed review through seven later reviews and a final pass on another session.

- [brief_queue.py](../../../../llm-dlc/tools/brief_queue.py)
- [handover_policy.py](../../../../llm-dlc/tools/handover_policy.py)
- [session_replay.py](../../../../llm-dlc/tools/loop_review/session_replay.py)
- [sessions.md](../../../../llm-dlc/tools/loop_review/sessions.md)
- [test_review_phase.py](../../../../llm-dlc/tools/test_review_phase.py)

```json
{
  "brief": "getintheloop-north-star",
  "evidence": {
    "llm-dlc/tools/brief_queue.py": "b13be480d4e74ed9443d57f2a108c21e97c1e6f54aab97826d55bdc976ccabec",
    "llm-dlc/tools/handover_policy.py": "5ae3b2a567f9010c3847ef06deded0a2ec2c0e31e53450ec804201ede4fcd861",
    "llm-dlc/tools/loop_review/session_replay.py": "ddf874c993ed3160cca73d1e7989787ff4a80ee02bf8b1ecece2be58f258d347",
    "llm-dlc/tools/loop_review/sessions.md": "be6fb8cbbd4a8b4753bd02ab06f9ac38ee5cc737f340227b9a7d48900936c5d5",
    "llm-dlc/tools/test_review_phase.py": "276af36471a7a382687b7aa4ee912d502aa6dffabc75a53026c24d04ca5d5951"
  },
  "id": "session-handover-review",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "The watcher preserves the measured handover through an interrupted review launch. Offline replay checks a snapshot and follows a changed review through seven later reviews and a final pass on another session.",
  "title": "Trace a compaction change across sessions and briefs"
}
```
