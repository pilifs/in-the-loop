# Preserve a distinct prior session when replaying a fork

A proving run can leave one session and start a child of another. Replaying an edited handover now withholds subsequent observations on the abandoned session and keeps the parent read-only. Checkpoints spanning this case require the corrected reader. The original worker response and session restart pins still reproduce.

- [causal.rs](../../../../engine/src/causal.rs)
- [session_case.py](../../../../llm-dlc/tools/loop_review/session_case.py)
- [sessions.py](../../../../llm-dlc/tools/loop_review/sessions.py)
- [test_loop_causal.py](../../../../llm-dlc/tools/test_loop_causal.py)

```json
{
  "brief": "getintheloop-north-star-2",
  "evidence": {
    "engine/src/causal.rs": "1869a257043a49b843bac44e107511775bf33573c7580daa8ee60b827fa242e0",
    "llm-dlc/tools/loop_review/session_case.py": "efdb225234339069de6654867dc9aee8d2fb78e6d8f2177941fc38386ddd7363",
    "llm-dlc/tools/loop_review/sessions.py": "bb8c769a9eb22c41224ab2b41477ce24e94bb2ae9264727854de4e53b15e90da",
    "llm-dlc/tools/test_loop_causal.py": "31c7ee31a56ce15684ade9c107900af5ba40b33909492d08753234d92fb24a50"
  },
  "id": "three-session-handovers",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "A proving run can leave one session and start a child of another. Replaying an edited handover now withholds subsequent observations on the abandoned session and keeps the parent read-only. Checkpoints spanning this case require the corrected reader. The original worker response and session restart pins still reproduce.",
  "title": "Preserve a distinct prior session when replaying a fork"
}
```
